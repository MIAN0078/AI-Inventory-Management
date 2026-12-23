
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, EmailStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CompanyContext, get_company_context, require_roles
from app.db.session import get_db
from app.models import Supplier, User, UserRole

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


class SupplierCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    contact_person: str | None = Field(default=None, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    address: str | None = None
    notes: str | None = None


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    contact_person: str | None = Field(default=None, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    address: str | None = None
    notes: str | None = None


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    contact_person: str | None
    email: str | None
    phone: str | None
    address: str | None
    notes: str | None
    is_active: bool


@router.get("", response_model=list[SupplierOut])
def list_suppliers(
    include_inactive: bool = False,
    context: CompanyContext = Depends(get_company_context),
    db: Session = Depends(get_db),
):
    query = select(Supplier).where(
        Supplier.company_id == context.company.id
    )

    if not include_inactive:
        query = query.where(Supplier.is_active.is_(True))

    return db.scalars(query.order_by(Supplier.name)).all()


@router.post("", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    supplier = Supplier(
        company_id=context.company.id,
        **payload.model_dump(),
    )
    db.add(supplier)

    try:
        db.commit()
        db.refresh(supplier)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A supplier with this name already exists",
        ) from exc

    return supplier


@router.patch("/{supplier_id}", response_model=SupplierOut)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    supplier = db.scalar(
        select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.company_id == context.company.id,
        )
    )

    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, key, value)

    try:
        db.commit()
        db.refresh(supplier)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A supplier with this name already exists",
        ) from exc

    return supplier


@router.delete("/{supplier_id}", response_model=SupplierOut)
def deactivate_supplier(
    supplier_id: int,
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    supplier = db.scalar(
        select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.company_id == context.company.id,
        )
    )

    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    supplier.is_active = False
    db.commit()
    db.refresh(supplier)
    return supplier
