from fastapi import APIRouter, HTTPException, Query

from app.models.event_model import (
    CsvImportRequest,
    CsvImportResult,
    ExposureSummary,
    RouteCreate,
    RouteOut,
    SupplierCreate,
    SupplierOut,
)
from app.services import supply_chain_service as sc

router = APIRouter()


@router.get("/suppliers", response_model=list[SupplierOut])
def get_suppliers():
    return sc.list_suppliers()


@router.post("/suppliers", response_model=SupplierOut, status_code=201)
def add_supplier(req: SupplierCreate):
    try:
        return sc.create_supplier(req.name, req.country, req.city, req.category, req.spend_share)
    except sc.DuplicateSupplierError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.put("/suppliers/{supplier_id}", response_model=SupplierOut)
def edit_supplier(supplier_id: int, req: SupplierCreate):
    try:
        return sc.update_supplier(supplier_id, req.name, req.country, req.city, req.category, req.spend_share)
    except sc.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except sc.DuplicateSupplierError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/suppliers/{supplier_id}", status_code=204)
def remove_supplier(supplier_id: int):
    try:
        sc.delete_supplier(supplier_id)
    except sc.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/suppliers/import", response_model=CsvImportResult)
def import_suppliers(req: CsvImportRequest):
    return sc.import_suppliers_csv(req.csv_text)


@router.post("/suppliers/demo", response_model=CsvImportResult)
def import_demo_suppliers():
    return sc.load_demo_suppliers()


@router.get("/routes", response_model=list[RouteOut])
def get_routes():
    return sc.list_routes()


@router.post("/routes", response_model=RouteOut, status_code=201)
def add_route(req: RouteCreate):
    try:
        return sc.create_route(req.origin, req.destination, req.via_points, req.name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.put("/routes/{route_id}", response_model=RouteOut)
def edit_route(route_id: int, req: RouteCreate):
    try:
        return sc.update_route(route_id, req.origin, req.destination, req.via_points, req.name)
    except sc.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/routes/{route_id}", status_code=204)
def remove_route(route_id: int):
    try:
        sc.delete_route(route_id)
    except sc.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/exposure", response_model=ExposureSummary)
def get_exposure(limit: int = Query(default=100, ge=1, le=500)):
    return sc.calculate_exposure(limit=limit)
