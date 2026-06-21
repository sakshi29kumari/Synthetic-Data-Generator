from database.connection import SessionLocal
from database.models import HCP, RX, RepActivity, CustomDatasetRow, DatasetHistory

def save_hcp_data(hcp_data, batch_id):
    db = SessionLocal()
    try:
        for hcp in hcp_data:
            existing = db.query(HCP).filter(
                HCP.hcp_id == hcp["hcp_id"],
                HCP.batch_id == batch_id
            ).first()
            if existing:
                continue
            row = HCP(
                batch_id=batch_id,
                hcp_id=hcp["hcp_id"],
                first_name=hcp["first_name"],
                last_name=hcp["last_name"],
                specialty=hcp["specialty"],
                segment=hcp["segment"],
                region=hcp["region"],
                territory=hcp["territory"],
                target_flag=hcp["target_flag"]
            )
            db.add(row)
        db.commit()
    finally:
        db.close()

def save_rx_data(rx_data, batch_id):
    db = SessionLocal()
    try:
        for rx in rx_data:
            existing = db.query(RX).filter(
                RX.rx_id == rx["rx_id"],
                RX.batch_id == batch_id
            ).first()
            if existing:
                continue
            row = RX(
                batch_id=batch_id,
                rx_id=rx["rx_id"],
                hcp_id=rx["hcp_id"],
                product=rx["product"],
                period=rx["period"],
                trx=rx["trx"],
                nrx=rx["nrx"],
                units=rx["units"]
            )
            db.add(row)
        db.commit()
    finally:
        db.close()

def save_rep_data(rep_data, batch_id):
    db = SessionLocal()
    try:
        for call in rep_data:
            existing = db.query(RepActivity).filter(
                RepActivity.call_id == call["call_id"],
                RepActivity.batch_id == batch_id
            ).first()
            if existing:
                continue
            row = RepActivity(
                batch_id=batch_id,
                call_id=call["call_id"],
                rep_id=call["rep_id"],
                hcp_id=call["hcp_id"],
                call_date=call["call_date"],
                channel=call["channel"],
                product=call["product"],
                samples_dropped=call["samples_dropped"],
                duration_min=call["duration_min"]
            )
            db.add(row)
        db.commit()
    finally:
        db.close()

def get_hcp_preview(batch_id=None, limit=5):
    db = SessionLocal()
    try:
        query = db.query(HCP)
        if batch_id:
            query = query.filter(HCP.batch_id == batch_id)
        data = query.limit(limit).all()
        result = []
        for row in data:
            result.append({
                "hcp_id": row.hcp_id,
                "first_name": row.first_name,
                "last_name": row.last_name,
                "specialty": row.specialty,
                "segment": row.segment,
                "region": row.region,
                "territory": row.territory,
                "target_flag": row.target_flag
            })
        return result
    finally:
        db.close()


def get_rx_preview(batch_id=None, limit=5):
    db = SessionLocal()
    try:
        query = db.query(RX)
        if batch_id:
            query = query.filter(RX.batch_id == batch_id)
        data = query.limit(limit).all()
        result = []
        for row in data:
            result.append({
                "rx_id": row.rx_id,
                "hcp_id": row.hcp_id,
                "product": row.product,
                "period": row.period,
                "trx": row.trx,
                "nrx": row.nrx,
                "units": row.units
            })
        return result
    finally:
        db.close()


def get_rep_preview(batch_id=None, limit=5):
    db = SessionLocal()
    try:
        query = db.query(RepActivity)
        if batch_id:
            query = query.filter(RepActivity.batch_id == batch_id)
        data = query.limit(limit).all()
        result = []
        for row in data:
            result.append({
                "call_id": row.call_id,
                "rep_id": row.rep_id,
                "hcp_id": row.hcp_id,
                "call_date": row.call_date,
                "channel": row.channel,
                "product": row.product,
                "samples_dropped": row.samples_dropped,
                "duration_min": row.duration_min
            })
        return result
    finally:
        db.close()

def save_custom_data(batch_id: str, dataset_name: str, rows: list):
    db = SessionLocal()
    try:
        for idx, row_dict in enumerate(rows):
            row = CustomDatasetRow(
                batch_id=batch_id,
                dataset_name=dataset_name,
                row_index=idx,
                data=row_dict
            )
            db.add(row)
        db.commit()
    finally:
        db.close()

def get_custom_preview(batch_id: str, limit: int = 100):
    db = SessionLocal()
    try:
        data = db.query(CustomDatasetRow).filter(
            CustomDatasetRow.batch_id == batch_id
        ).order_by(CustomDatasetRow.dataset_name, CustomDatasetRow.row_index).all()
        
        if not data:
            return None
            
        tables = {}
        for row in data:
            table_name = row.dataset_name
            actual_table = table_name.split(":")[-1] if ":" in table_name else table_name
            if actual_table not in tables:
                tables[actual_table] = []
            if len(tables[actual_table]) < limit:
                tables[actual_table].append(row.data)
        return tables
    finally:
        db.close()

def save_dataset_history(batch_id: str, dataset_type: str, dataset_name: str, record_count: int):
    db = SessionLocal()
    try:
        row = DatasetHistory(
            batch_id=batch_id,
            dataset_type=dataset_type,
            dataset_name=dataset_name,
            record_count=record_count
        )
        db.add(row)
        db.commit()
    finally:
        db.close()

def get_dataset_history():
    db = SessionLocal()
    try:
        data = db.query(DatasetHistory).order_by(DatasetHistory.created_at.desc()).all()
        return [
            {
                "batch_id": row.batch_id,
                "dataset_type": row.dataset_type,
                "dataset_name": row.dataset_name,
                "record_count": row.record_count,
                "created_at": row.created_at.isoformat() if row.created_at else None
            } for row in data
        ]
    finally:
        db.close()