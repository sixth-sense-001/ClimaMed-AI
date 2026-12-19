"""Seed the ClimaMed AI prototype database with clearly-simulated demo data.

Creates (idempotently, keyed on stable codes):
- one demo facility (DEMO-FAC-01)
- ACT medicine catalogue entries + facility-medicine links
- inventory batches with varied expiry dates (FEFO demo), stock movements,
  one pending and one received delivery
- 24 months of synthetic monthly malaria observations and climate observations
- a few medicine-consumption records

Everything created is marked ``is_simulated=True``. Run from the backend dir:

    python scripts/seed_demo.py
"""

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import math
import random
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.climate import ClimateObservation
from app.models.disease import DiseaseObservation
from app.models.enums import DeliveryStatus, MovementType
from app.models.facility import Facility
from app.models.inventory import (
    Delivery,
    DeliveryItem,
    InventoryBatch,
    StockMovement,
)
from app.models.medicine import (
    FacilityMedicine,
    Medicine,
    MedicineConsumption,
)

FACILITY_CODE = "DEMO-FAC-01"
DISEASE_CODE = "MALARIA"
N_MONTHS = 24


def month_start(offset: int) -> date:
    """First day of the month `offset` months before the current month."""
    today = date.today()
    m = today.month - 1 - offset
    y = today.year + m // 12
    return date(y, m % 12 + 1, 1)


def _next_month(d: date) -> date:
    m = d.month % 12 + 1
    y = d.year + (1 if d.month == 12 else 0)
    return date(y, m, 1)


def month_period(offset: int) -> tuple[date, date]:
    start = month_start(offset)
    return start, _next_month(start) - timedelta(days=1)


def main() -> None:
    rng = random.Random(2026)
    db = SessionLocal()
    try:
        # --- Facility ---
        facility = db.scalars(
            select(Facility).where(Facility.facility_code == FACILITY_CODE)
        ).first()
        if facility is None:
            facility = Facility(
                name="Kigali Demo Health Facility",
                facility_code=FACILITY_CODE,
                district="Kicukiro",
                province_or_region="Kigali",
                country="Rwanda",
                facility_type="health_center",
                latitude=-1.9536,
                longitude=30.0605,
                is_active=True,
            )
            db.add(facility)
            db.flush()
            print(f"created facility {facility.id} ({FACILITY_CODE})")
        else:
            print(f"facility exists: {facility.id} ({FACILITY_CODE})")

        # --- Medicines ---
        med_defs = [
            {
                "product_code": "ACT-ALU-24-D",
                "generic_name": "Artemether-Lumefantrine 20/120 mg (demo)",
                "formulation": "tablet",
                "strength": "20/120 mg",
                "medicine_category": "ACT",
                "inventory_unit": "treatment_course",
                "description": "Simulated ACT product for uncomplicated malaria demo.",
            },
            {
                "product_code": "ACT-ASAQ-D",
                "generic_name": "Artesunate-Amodiaquine (demo)",
                "formulation": "tablet",
                "strength": "as per demo",
                "medicine_category": "ACT",
                "inventory_unit": "treatment_course",
                "description": "Simulated alternative ACT for demo comparisons.",
            },
        ]
        medicines = {}
        for md in med_defs:
            med = db.scalars(
                select(Medicine).where(Medicine.product_code == md["product_code"])
            ).first()
            if med is None:
                med = Medicine(**md)
                db.add(med)
                db.flush()
                print(f"created medicine {med.id} ({md['product_code']})")
            medicines[md["product_code"]] = med

        # --- FacilityMedicine links ---
        fm_links = {}
        fm_params = {
            "ACT-ALU-24-D": {"safety_stock_quantity": 60, "reorder_threshold": 40,
                            "lead_time_days": 14},
            "ACT-ASAQ-D": {"safety_stock_quantity": 30, "reorder_threshold": 20,
                           "lead_time_days": 21},
        }
        for code, med in medicines.items():
            link = db.scalars(
                select(FacilityMedicine).where(
                    FacilityMedicine.facility_id == facility.id,
                    FacilityMedicine.medicine_id == med.id,
                )
            ).first()
            if link is None:
                link = FacilityMedicine(
                    facility_id=facility.id,
                    medicine_id=med.id,
                    is_active=True,
                    **fm_params[code],
                )
                db.add(link)
                db.flush()
                print(f"created facility_medicine {link.id} ({code})")
            fm_links[code] = link

        # --- Inventory batches (FEFO variety) ---
        today = date.today()
        batch_defs = [
            # (fm code, batch_number, qty_received, qty_remaining, received_ago_days, expiry_in_days)
            ("ACT-ALU-24-D", "ALU-2025-011", 300, 90, 200, 45),     # expires soon -> FEFO first
            ("ACT-ALU-24-D", "ALU-2025-118", 400, 80, 120, 200),
            ("ACT-ALU-24-D", "ALU-2026-042", 350, 60, 30, 400),
            ("ACT-ASAQ-D", "ASAQ-2025-207", 150, 110, 180, 75),    # expires moderately soon
            ("ACT-ASAQ-D", "ASAQ-2026-019", 200, 40, 20, 500),
        ]
        existing_batches = db.scalars(
            select(InventoryBatch).where(
                InventoryBatch.facility_medicine_id.in_(
                    [l.id for l in fm_links.values()]
                )
            )
        ).all()
        existing_keys = {(b.facility_medicine_id, b.batch_number) for b in existing_batches}
        for code, bn, qr, qrem, recv_ago, exp_in in batch_defs:
            link = fm_links[code]
            if (link.id, bn) in existing_keys:
                continue
            db.add(InventoryBatch(
                facility_medicine_id=link.id,
                batch_number=bn,
                quantity_received=qr,
                quantity_remaining=qrem,
                received_date=today - timedelta(days=recv_ago),
                expiry_date=today + timedelta(days=exp_in),
                unit_cost=1.8 if code == "ACT-ALU-24-D" else 2.1,
                is_simulated=True,
            ))
            print(f"created batch {bn} for {code}")
        db.flush()

        # --- Stock movements (recent history) ---
        alu_link = fm_links["ACT-ALU-24-D"]
        alu_batches = db.scalars(
            select(InventoryBatch).where(
                InventoryBatch.facility_medicine_id == alu_link.id
            ).order_by(InventoryBatch.expiry_date)
        ).all()
        if alu_batches and not db.scalars(
            select(StockMovement).where(
                StockMovement.inventory_batch_id == alu_batches[0].id
            )
        ).first():
            for i, (mtype, qty) in enumerate(
                [(MovementType.RECEIPT, 300), (MovementType.DISPENSE, 120),
                 (MovementType.ADJUSTMENT, 0)][:2]
            ):
                if qty == 0:
                    continue
                db.add(StockMovement(
                    inventory_batch_id=alu_batches[0].id,
                    movement_type=mtype,
                    quantity=qty,
                    reference=f"SEED-{mtype.value}-{i}",
                    notes="Simulated seed movement.",
                    occurred_at=today - timedelta(days=10 + i * 5),
                    is_simulated=True,
                ))
            print("created seed stock movements")

        # --- Deliveries ---
        existing_deliveries = db.scalars(
            select(Delivery).where(Delivery.facility_id == facility.id)
        ).all()
        if not existing_deliveries:
            received = Delivery(
                facility_id=facility.id,
                delivery_reference="PO-DEMO-0001",
                supplier_name="Demo Medical Supplier",
                ordered_date=today - timedelta(days=40),
                received_date=today - timedelta(days=28),
                delivery_status=DeliveryStatus.RECEIVED,
                notes="Simulated received delivery.",
                is_simulated=True,
            )
            db.add(received)
            db.flush()
            db.add(DeliveryItem(
                delivery_id=received.id,
                facility_medicine_id=alu_link.id,
                quantity_ordered=200,
                quantity_received=200,
            ))

            pending = Delivery(
                facility_id=facility.id,
                delivery_reference="PO-DEMO-0002",
                supplier_name="Demo Medical Supplier",
                ordered_date=today - timedelta(days=5),
                received_date=None,
                delivery_status=DeliveryStatus.PENDING,
                notes="Simulated pending delivery — on order only; "
                      "not counted as stock until received.",
                is_simulated=True,
            )
            db.add(pending)
            db.flush()
            db.add(DeliveryItem(
                delivery_id=pending.id,
                facility_medicine_id=alu_link.id,
                quantity_ordered=150,
                quantity_received=0,
            ))
            db.add(DeliveryItem(
                delivery_id=pending.id,
                facility_medicine_id=fm_links["ACT-ASAQ-D"].id,
                quantity_ordered=80,
                quantity_received=0,
            ))
            print("created deliveries PO-DEMO-0001/0002")

        # --- Disease observations: 24 monthly periods ending last month ---
        existing_obs = db.scalar(
            select(DiseaseObservation).where(
                DiseaseObservation.facility_id == facility.id
            ).limit(1)
        )
        if existing_obs is None:
            for offset in range(N_MONTHS - 1, 0, -1):
                start, end = month_period(offset)
                # seasonal peak around months offset ~7-9 (roughly Mar-Apr)
                seasonal = 1.0 + 0.55 * math.sin(2 * math.pi * (3 - offset % 12) / 12)
                cases = int(round(90 * seasonal + rng.gauss(0, 18)))
                cases = max(cases, 5)
                db.add(DiseaseObservation(
                    facility_id=facility.id,
                    disease_code=DISEASE_CODE,
                    disease_name="Malaria (simulated)",
                    period_start=start,
                    period_end=end,
                    reported_cases=cases,
                    data_source="SIMULATED seed",
                    is_simulated=True,
                ))
            print(f"created {N_MONTHS} disease observations")

        # --- Climate observations: one per month, same window ---
        existing_climate = db.scalar(
            select(ClimateObservation).where(
                ClimateObservation.facility_id == facility.id
            ).limit(1)
        )
        if existing_climate is None:
            for offset in range(N_MONTHS - 1, 0, -1):
                start, _ = month_period(offset)
                wet = max(math.cos(2 * math.pi * (offset % 12 - 1) / 12), 0)
                rainfall = max(70 + 120 * wet + rng.gauss(0, 18), 0.0)
                temp = 24 + 3 * math.sin(2 * math.pi * (offset % 12 - 4) / 12) \
                    + rng.gauss(0, 0.7)
                humidity = min(max(68 + 0.32 * rainfall + rng.gauss(0, 3),
                                   20.0), 100.0)
                db.add(ClimateObservation(
                    facility_id=facility.id,
                    observed_on=start,
                    rainfall_mm=round(rainfall, 1),
                    mean_temperature_c=round(temp, 1),
                    relative_humidity_pct=round(humidity, 1),
                    data_source="SIMULATED seed",
                    is_simulated=True,
                ))
            print(f"created {N_MONTHS} climate observations")

        # --- Medicine consumptions (a few months) ---
        existing_cons = db.scalar(
            select(MedicineConsumption).where(
                MedicineConsumption.facility_medicine_id == alu_link.id
            ).limit(1)
        )
        if existing_cons is None:
            for offset in (2, 1):
                start, end = month_period(offset)
                db.add(MedicineConsumption(
                    facility_medicine_id=alu_link.id,
                    period_start=start,
                    period_end=end,
                    quantity_dispensed=rng.randint(60, 110),
                    data_source="SIMULATED seed",
                    is_simulated=True,
                ))
            print("created consumption records")

        db.commit()

        # --- Baseline simulation run (idempotent) ---
        # Judges and demo users should land on populated dashboards, so the
        # seed guarantees one default-scenario run exists. Existing runs are
        # never touched.
        from app.models.simulation import SimulationRun
        from app.services.simulation import execute_run

        existing_run = db.scalars(
            select(SimulationRun).where(
                SimulationRun.facility_id == facility.id
            )
        ).first()
        if existing_run is None:
            run = execute_run(
                db,
                facility_id=facility.id,
                scenario_id=None,
                params_override=None,
                horizon_months=3,
            )
            print(f"created baseline simulation run {run.id}")
        else:
            print(f"simulation run already exists ({existing_run.id}) — keeping it")

        print("SEED COMPLETE")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
