from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_company, get_current_user, require_roles
from app.db.session import get_db
from app.models import Company, Product, StockAdjustment, User, UserRole
from app.schemas import (
    ProductCreate,
    ProductRead,
    ProductUpdate,
    StockAdjustmentCreate,
    StockAdjustmentHistoryRead,
    StockAdjustmentRead,
)

router = APIRouter(prefix="/products", tags=["products"])


def find_product(db: Session, product_id: int, company_id: int) -> Product:
    product = db.scalar(
        select(Product).where(
            Product.id == product_id,
            Product.company_id == company_id,
            Product.is_active.is_(True),
        )
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.get("", response_model=list[ProductRead])
def list_products(
    search: str | None = Query(default=None, max_length=160),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    company: Company = Depends(get_current_company),
):
    query = (
        select(Product)
        .where(Product.is_active.is_(True), Product.company_id == company.id)
        .order_by(Product.name, Product.id)
        .offset(skip)
        .limit(limit)
    )
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Product.name.ilike(term),
                Product.sku.ilike(term),
                Product.category.ilike(term),
                Product.supplier_name.ilike(term),
            )
        )
    return list(db.scalars(query))


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN)),
    company: Company = Depends(get_current_company),
):
    product = Product(
        company_id=company.id,
        sku=payload.sku.strip(),
        name=payload.name.strip(),
        description=payload.description,
        category=payload.category,
        unit_price=payload.unit_price,
        cost_price=payload.cost_price,
        supplier_name=payload.supplier_name,
        quantity_on_hand=payload.initial_stock,
        reorder_level=payload.reorder_level,
    )
    db.add(product)
    try:
        db.flush()
        if payload.initial_stock:
            db.add(
                StockAdjustment(
                    product=product,
                    company_id=company.id,
                    user_id=user.id,
                    delta=payload.initial_stock,
                    quantity_after=payload.initial_stock,
                    reason="Initial stock",
                )
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A product with that SKU already exists") from exc
    db.refresh(product)
    return product


@router.post("/{product_id}/adjustments", response_model=StockAdjustmentRead, status_code=201)
def adjust_stock(
    product_id: int,
    payload: StockAdjustmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    company: Company = Depends(get_current_company),
):
    product = db.scalar(
        select(Product)
        .where(
            Product.id == product_id,
            Product.company_id == company.id,
            Product.is_active.is_(True),
        )
        .with_for_update()
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    adjusted_quantity = product.quantity_on_hand + payload.delta
    if adjusted_quantity < 0:
        raise HTTPException(status_code=422, detail="Stock quantity cannot become negative")
    product.quantity_on_hand = adjusted_quantity
    adjustment = StockAdjustment(
        product=product,
        company_id=company.id,
        user_id=user.id,
        delta=payload.delta,
        quantity_after=adjusted_quantity,
        reason=payload.reason.strip(),
    )
    db.add(adjustment)
    db.commit()
    db.refresh(adjustment)
    return adjustment


@router.get("/{product_id}/adjustments", response_model=list[StockAdjustmentHistoryRead])
def list_stock_adjustments(
    product_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    company: Company = Depends(get_current_company),
):
    find_product(db, product_id, company.id)
    query = (
        select(
            StockAdjustment.id,
            StockAdjustment.product_id,
            StockAdjustment.user_id,
            User.email.label("user_email"),
            StockAdjustment.delta,
            StockAdjustment.quantity_after,
            StockAdjustment.reason,
            StockAdjustment.created_at,
        )
        .outerjoin(User, User.id == StockAdjustment.user_id)
        .where(StockAdjustment.product_id == product_id, StockAdjustment.company_id == company.id)
        .order_by(StockAdjustment.created_at.desc(), StockAdjustment.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return [StockAdjustmentHistoryRead.model_validate(row._mapping) for row in db.execute(query)]


@router.get("/{product_id}", response_model=ProductRead)
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    company: Company = Depends(get_current_company),
):
    return find_product(db, product_id, company.id)


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    company: Company = Depends(get_current_company),
):
    product = find_product(db, product_id, company.id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value.strip() if field in {"sku", "name"} and value is not None else value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A product with that SKU already exists") from exc
    db.refresh(product)
    return product


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    company: Company = Depends(get_current_company),
):
    product = find_product(db, product_id, company.id)
    product.is_active = False
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
