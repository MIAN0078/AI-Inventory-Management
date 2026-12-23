
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import CompanyContext, get_company_context, require_roles
from app.db.session import get_db
from app.models import (
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    PurchaseReceipt,
    StockAdjustment,
    Supplier,
    User,
    UserRole,
)
from app.schemas import (
    PurchaseOrderCreate,
    PurchaseOrderRead,
    PurchaseOrderStatusUpdate,
    PurchaseReceiptCreate,
)

router = APIRouter(prefix="/purchase-orders", tags=["Purchasing"])


def get_order(db: Session, order_id: int, company_id: int):
    order = db.scalar(
        select(PurchaseOrder)
        .options(selectinload(PurchaseOrder.items))
        .where(
            PurchaseOrder.id == order_id,
            PurchaseOrder.company_id == company_id,
        )
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return order


@router.get("", response_model=list[PurchaseOrderRead])
def list_purchase_orders(
    context: CompanyContext = Depends(get_company_context),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(PurchaseOrder)
        .options(selectinload(PurchaseOrder.items))
        .where(PurchaseOrder.company_id == context.company.id)
        .order_by(PurchaseOrder.created_at.desc())
    ).all()


@router.get("/{order_id}", response_model=PurchaseOrderRead)
def get_purchase_order(
    order_id: int,
    context: CompanyContext = Depends(get_company_context),
    db: Session = Depends(get_db),
):
    return get_order(db, order_id, context.company.id)


@router.post(
    "",
    response_model=PurchaseOrderRead,
    status_code=status.HTTP_201_CREATED,
)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    company_id = context.company.id

    supplier = db.scalar(
        select(Supplier).where(
            Supplier.id == payload.supplier_id,
            Supplier.company_id == company_id,
            Supplier.is_active.is_(True),
        )
    )
    if supplier is None:
        raise HTTPException(status_code=404, detail="Active supplier not found")

    product_ids = {item.product_id for item in payload.items}
    products = db.scalars(
        select(Product).where(
            Product.id.in_(product_ids),
            Product.company_id == company_id,
            Product.is_active.is_(True),
        )
    ).all()

    if len(products) != len(product_ids):
        raise HTTPException(status_code=422, detail="One or more products are invalid")

    total = sum(
        (item.unit_cost * item.ordered_quantity for item in payload.items),
        Decimal("0.00"),
    )

    order = PurchaseOrder(
        company_id=company_id,
        supplier_id=supplier.id,
        order_number=payload.order_number.strip(),
        order_date=payload.order_date,
        expected_date=payload.expected_date,
        notes=payload.notes,
        total_amount=total,
        created_by=context.user.id,
        status=PurchaseOrderStatus.DRAFT,
    )
    db.add(order)

    try:
        db.flush()
        for item in payload.items:
            db.add(
                PurchaseOrderItem(
                    company_id=company_id,
                    purchase_order_id=order.id,
                    product_id=item.product_id,
                    ordered_quantity=item.ordered_quantity,
                    received_quantity=0,
                    unit_cost=item.unit_cost,
                )
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Order number already exists or order data conflicts",
        ) from exc

    return get_order(db, order.id, company_id)


@router.patch("/{order_id}/status", response_model=PurchaseOrderRead)
def update_purchase_order_status(
    order_id: int,
    payload: PurchaseOrderStatusUpdate,
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    order = get_order(db, order_id, context.company.id)

    if order.status in {
        PurchaseOrderStatus.RECEIVED,
        PurchaseOrderStatus.CANCELLED,
    }:
        raise HTTPException(status_code=409, detail="This order is already closed")

    if payload.status not in {
        PurchaseOrderStatus.ORDERED,
        PurchaseOrderStatus.CANCELLED,
    }:
        raise HTTPException(
            status_code=422,
            detail="Only ORDERED or CANCELLED can be set manually",
        )

    if payload.status == PurchaseOrderStatus.CANCELLED and any(
        item.received_quantity > 0 for item in order.items
    ):
        raise HTTPException(
            status_code=409,
            detail="An order with received items cannot be cancelled",
        )

    order.status = payload.status
    db.commit()
    return get_order(db, order.id, context.company.id)


@router.post(
    "/{order_id}/items/{item_id}/receive",
    response_model=PurchaseOrderRead,
)
def receive_purchase_order_item(
    order_id: int,
    item_id: int,
    payload: PurchaseReceiptCreate,
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    company_id = context.company.id

    order = db.scalar(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.id == order_id,
            PurchaseOrder.company_id == company_id,
        )
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")

    if order.status not in {
        PurchaseOrderStatus.ORDERED,
        PurchaseOrderStatus.PARTIALLY_RECEIVED,
    }:
        raise HTTPException(
            status_code=409,
            detail="Order must be ORDERED before receiving stock",
        )

    item = db.scalar(
        select(PurchaseOrderItem)
        .where(
            PurchaseOrderItem.id == item_id,
            PurchaseOrderItem.purchase_order_id == order_id,
            PurchaseOrderItem.company_id == company_id,
        )
        .with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Purchase order item not found")

    product = db.scalar(
        select(Product)
        .where(
            Product.id == item.product_id,
            Product.company_id == company_id,
            Product.is_active.is_(True),
        )
        .with_for_update()
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Active product not found")

    remaining = item.ordered_quantity - item.received_quantity
    if payload.quantity_received > remaining:
        raise HTTPException(
            status_code=422,
            detail=f"Only {remaining} units remain to be received",
        )

    new_quantity = product.quantity_on_hand + payload.quantity_received
    item.received_quantity += payload.quantity_received
    product.quantity_on_hand = new_quantity

    db.add(
        PurchaseReceipt(
            company_id=company_id,
            purchase_order_item_id=item.id,
            quantity_received=payload.quantity_received,
            received_by=context.user.id,
            notes=payload.notes,
        )
    )
    db.add(
        StockAdjustment(
            product=product,
            company_id=company_id,
            user_id=context.user.id,
            delta=payload.quantity_received,
            quantity_after=new_quantity,
            reason=f"Purchase order {order.order_number} received",
        )
    )

    all_items = db.scalars(
        select(PurchaseOrderItem).where(
            PurchaseOrderItem.purchase_order_id == order.id,
            PurchaseOrderItem.company_id == company_id,
        )
    ).all()

    fully_received = all(
        entry.received_quantity == entry.ordered_quantity
        for entry in all_items
    )
    order.status = (
        PurchaseOrderStatus.RECEIVED
        if fully_received
        else PurchaseOrderStatus.PARTIALLY_RECEIVED
    )

    db.commit()
    return get_order(db, order.id, company_id)
