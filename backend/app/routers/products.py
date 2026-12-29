import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_salon_admin
from app.booking_rules import lock_salon
from app.database import get_db
from app.models import Product
from app.schemas.archive import ArchiveRequest
from app.schemas.product import ProductCreateRequest, ProductRead, ProductRequest, StockChangeRequest

router = APIRouter(prefix="/dashboard/products", tags=["products"])


def _own_product(product_id: uuid.UUID, admin: dict, db: Session) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.get("", response_model=list[ProductRead])
def list_products(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    return db.query(Product).filter(Product.salon_id == uuid.UUID(admin["salon_id"])).order_by(Product.name).all()


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreateRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    product = Product(salon_id=uuid.UUID(admin["salon_id"]), **payload.model_dump())
    db.add(product)
    audit.record(db, admin, "product.created", product.name, {"stock": ["", str(payload.stock)]})
    db.commit()
    return product


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: uuid.UUID, payload: ProductRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    product = _own_product(product_id, admin, db)
    for field, value in payload.model_dump().items():
        setattr(product, field, value)
    audit.record(db, admin, "product.changed", product.name, audit.changed_fields(product))
    db.commit()
    return product


@router.post("/{product_id}/stock", response_model=ProductRead)
def change_stock(
    product_id: uuid.UUID, payload: StockChangeRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    lock_salon(db, uuid.UUID(admin["salon_id"]))  # the same lock as sales
    product = _own_product(product_id, admin, db)
    before = product.stock
    if before + payload.change < 0:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"There are only {before} in stock.")
    product.stock = before + payload.change
    audit.record(db, admin, "product.stock", product.name, {"stock": [str(before), str(product.stock)], "reason": ["", payload.reason]})
    db.commit()
    return product


@router.put("/{product_id}/archived", response_model=ProductRead)
def archive_product(
    product_id: uuid.UUID, payload: ArchiveRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    product = _own_product(product_id, admin, db)
    if product.archived != payload.archived:
        product.archived = payload.archived
        audit.record(db, admin, "product.archived" if product.archived else "product.restored", product.name)
        db.commit()
    return product
