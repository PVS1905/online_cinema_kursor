from database.models.accounts import TokenBaseModel
from .worker import celery_src
from ..database.session_postgresql_sync import get_sync_postgresql_session
from datetime import datetime


@celery_src.task
def delete_expired_tokens():
    db = get_sync_postgresql_session()
    now = datetime.now(timezone.utc)

    try:
        deleted_count = 0
        for model in TOKEN_MODELS:
            expired_tokens = db.query(model).filter(model.expires_at < now).all()
            for token in expired_tokens:
                db.delete(token)
            deleted_count += len(expired_tokens)

        db.commit()
        return f"Deleted {deleted_count} tokens"
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()
