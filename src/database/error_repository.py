from sqlalchemy.orm import sessionmaker
from src.database.db import engine
from src.database.models import ErrorLog

Session = sessionmaker(bind=engine)


def log_error(user_id, error_type, error_message, stack_trace=None):
    """Log an error to the database."""
    session = Session()
    try:
        error_log = ErrorLog(
            user_id=user_id,
            error_type=error_type,
            error_message=error_message,
            stack_trace=stack_trace
        )
        session.add(error_log)
        session.commit()
        return error_log.id
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()
