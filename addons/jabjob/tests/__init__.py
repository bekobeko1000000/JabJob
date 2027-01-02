import os

# Employer verification is on in production; the older tests publish jobs for unverified
# companies, so it is off by default here (test_richer turns it on where it is tested).
os.environ.setdefault('JABJOB_VERIFY_EMPLOYERS', '0')

from . import test_storage
from . import test_flow
from . import test_api
from . import test_catalog_messaging
from . import test_media
from . import test_billing
from . import test_push
from . import test_report
from . import test_analytics
from . import test_fullapp
from . import test_richer
from . import test_closing
from . import test_tinder
from . import test_titles
from . import test_script_voice
from . import test_privacy
from . import test_viral
from . import test_interview
from . import test_screening
from . import test_cv_invite
from . import test_description
from . import test_job_chat
from . import test_workflow
from . import test_job_slides
from . import test_sessions
from . import test_qa_access
from . import test_qa_backoffice
from . import test_qa_happy
from . import test_qa_paywall
from . import test_qa_regression
