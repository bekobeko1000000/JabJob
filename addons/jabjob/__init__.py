import logging
import os

from . import models
from . import controllers


def _init_error_tracking():
    """Send errors to Sentry when SENTRY_DSN is set (deploy/.env). Includes the web app's
    errors, which it reports to /api/jabjob/client-error."""
    dsn = os.environ.get('SENTRY_DSN')
    if not dsn:
        return
    try:
        import sentry_sdk
        from sentry_sdk.integrations.logging import LoggingIntegration
    except ImportError:
        logging.getLogger(__name__).warning('SENTRY_DSN is set but sentry-sdk is not installed')
        return
    sentry_sdk.init(
        dsn=dsn,
        environment=os.environ.get('SENTRY_ENVIRONMENT', 'production'),
        integrations=[LoggingIntegration(level=logging.INFO, event_level=logging.ERROR)],
        send_default_pii=False,  # no phone numbers or addresses in error reports
        traces_sample_rate=0,
    )


_init_error_tracking()
