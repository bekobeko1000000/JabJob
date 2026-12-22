"""WhatsApp/SMS texts in English and Egyptian Arabic.

Each person gets messages in the language they use the app in
(res.partner.jabjob_lang, kept in step by the app through /auth/lang).
"""

TEXTS = {
    'otp': {
        'en': 'Your JabJob code is {code}. It expires in {minutes} minutes.',
        'ar': 'كود JabJob بتاعك {code}. صالح لمدة {minutes} دقايق.',
    },
    'not_selected': {
        'en': 'Thank you for applying to {job}. The employer has chosen other candidates this time. '
              'Your Vesume stays live for other jobs.',
        'ar': 'شكراً إنك قدّمت على {job}. صاحب الشغل اختار مرشحين تانيين المرة دي. '
              'الـ Vesume بتاعك لسه شغال لوظايف تانية.',
    },
    'questions': {
        'en': 'Good news: {employer} shortlisted you for {job}. Please answer {count} short video '
              'questions within {hours} hours.',
        'ar': 'خبر حلو: {employer} اختارك في القايمة المختصرة لوظيفة {job}. جاوب على {count} '
              'أسئلة بفيديو قصير خلال {hours} ساعة.',
    },
    'round2': {
        'en': 'You are invited to a round 2 interview for {job}. Open JabJob to choose a time.',
        'ar': 'إنت معزوم على مقابلة المرحلة التانية لوظيفة {job}. افتح JabJob واختار ميعاد.',
    },
    'hired': {
        'en': 'Congratulations! You were hired for {job}.',
        'ar': 'مبروك! اتعيّنت في وظيفة {job}.',
    },
    'round2_booked': {
        'en': 'Your round 2 interview for {job} is booked {when}. {location}',
        'ar': 'مقابلة المرحلة التانية لوظيفة {job} اتحجزت {when}. {location}',
    },
    'shortlisted': {
        'en': '{employer} liked your Vesume and shortlisted you for {job}.',
        'ar': '{employer} عجبه الـ Vesume بتاعك واختارك لوظيفة {job}.',
    },
    'payment': {
        'en': 'Thank you! Your JabJob {plan} plan is active until {until}.',
        'ar': 'شكراً! باقة JabJob {plan} شغالة لحد {until}.',
    },
    'video_hidden': {
        'en': 'JabJob hid one of your videos after a review because it breaks our rules. '
              'Reply here if you think this is a mistake.',
        'ar': 'JabJob خبّى فيديو من الفيديوهات بتاعتك بعد المراجعة عشان مخالف للقواعد. '
              'رد هنا لو شايف إن ده غلط.',
    },
    # Email to someone whose CV the employer has (models/cv_invite.py)
    'cv_invite_subject': {'en': '{company}: video interview for {job}', 'ar': '{company}: مقابلة فيديو لوظيفة {job}'},
    'cv_invite_hello': {'en': 'Hello {name},', 'ar': 'أهلاً {name}،'},
    'cv_invite_hello_plain': {'en': 'Hello,', 'ar': 'أهلاً،'},
    'cv_invite_body': {
        'en': '{company} has your CV and would like to know you better for the {job} job.\n\n'
              'Please respond with a short video interview: record a video resume of 30 to 60 seconds, then answer '
              'the video questions ({n}). You can do it from your phone, in one sitting, with no app to install.',
        'ar': '{company} عنده الـ CV بتاعك وحابب يتعرف عليك أكتر لوظيفة {job}.\n\n'
              'من فضلك رد بمقابلة فيديو قصيرة: سجّل فيديو عن نفسك من 30 لـ 60 ثانية، وبعدها جاوب على أسئلة '
              'الفيديو ({n}). تقدر تعملها من موبايلك في قعدة واحدة ومن غير ما تنزّل تطبيق.',
    },
    'cv_invite_button': {'en': 'Start the video interview', 'ar': 'ابدأ مقابلة الفيديو'},
    'cv_invite_footer': {
        'en': 'You received this because {company} has your CV and invited you through JabJob. JabJob keeps only your '
              'name and email for this invitation, not your CV, and deletes them within 90 days.',
        'ar': 'وصلتك الرسالة دي لأن {company} عنده الـ CV بتاعك وعزمك عن طريق JabJob. JabJob بيحتفظ باسمك وإيميلك بس '
              'عشان الدعوة دي، مش بالـ CV، وبيمسحهم خلال 90 يوم.',
    },
    'cv_invite_stop': {'en': 'Do not contact me again', 'ar': 'ماتبعتوليش تاني'},
    'employer_fallback': {'en': 'the employer', 'ar': 'صاحب الشغل'},
    'employer_fallback_cap': {'en': 'An employer', 'ar': 'صاحب شغل'},
    # Titles in the app's notifications centre (and push)
    'ttl_default': {'en': 'JabJob', 'ar': 'JabJob'},
    'ttl_shortlisted': {'en': 'You were shortlisted', 'ar': 'اتختارت في القايمة المختصرة'},
    'ttl_questions': {'en': 'Video questions to answer', 'ar': 'أسئلة فيديو مستنياك'},
    'ttl_round2': {'en': 'Invited to an interview', 'ar': 'معزوم على مقابلة'},
    'ttl_round2_booked': {'en': 'Interview booked', 'ar': 'المقابلة اتحجزت'},
    'ttl_hired': {'en': 'You got the job!', 'ar': 'الشغلانة بقت بتاعتك!'},
    'ttl_not_selected': {'en': 'Application update', 'ar': 'تحديث على طلبك'},
    'ttl_payment': {'en': 'Payment received', 'ar': 'الدفع وصل'},
    'ttl_video_hidden': {'en': 'A video was hidden', 'ar': 'فيديو اتخبّى'},
    'ttl_new_applicant': {'en': 'New applicant', 'ar': 'متقدم جديد'},
    'ttl_answers_in': {'en': 'Video answers received', 'ar': 'وصلت إجابات فيديو'},
    'ttl_slot_booked': {'en': 'Interview booked', 'ar': 'مقابلة اتحجزت'},
    'ttl_chat': {'en': 'New message', 'ar': 'رسالة جديدة'},
    'ttl_interview_reminder': {'en': 'Interview reminder', 'ar': 'تذكير بالمقابلة'},
    'ttl_job_alert': {'en': 'New jobs for you', 'ar': 'وظايف جديدة ليك'},
    'ttl_invite': {'en': 'Invitation to apply', 'ar': 'دعوة للتقديم'},
    'ttl_team': {'en': 'Team update', 'ar': 'تحديث للفريق'},
    'ttl_broadcast': {'en': 'News from JabJob', 'ar': 'أخبار من JabJob'},
    'ttl_verified': {'en': 'Company verified', 'ar': 'الشركة اتوثقت'},
    'ttl_withdrawn': {'en': 'Application withdrawn', 'ar': 'متقدم سحب طلبه'},
    'ttl_followed_job': {'en': 'New job from a company you follow', 'ar': 'وظيفة جديدة من شركة بتتابعها'},
    'ttl_verify': {'en': 'Verification request', 'ar': 'طلب توثيق'},
    'withdrawn': {
        'en': '{name} withdrew from {job}.',
        'ar': '{name} سحب طلبه من {job}.',
    },
    'followed_job': {
        'en': '{company} posted {job}.',
        'ar': '{company} نزّلت وظيفة {job}.',
    },
    # Messages for the new features
    'new_applicant': {
        'en': '{name} applied to {job}.',
        'ar': '{name} قدّم على {job}.',
    },
    'answers_in': {
        'en': '{name} answered the video questions for {job}.',
        'ar': '{name} جاوب على أسئلة الفيديو لوظيفة {job}.',
    },
    'slot_booked': {
        'en': '{name} booked an interview for {job} on {when}.',
        'ar': '{name} حجز مقابلة لوظيفة {job} يوم {when}.',
    },
    'chat': {
        'en': '{name}: {text}',
        'ar': '{name}: {text}',
    },
    'chat_whatsapp': {
        'en': 'You have a new message from {name} about {job} on JabJob. Open the app to reply.',
        'ar': 'عندك رسالة جديدة من {name} بخصوص {job} على JabJob. افتح التطبيق ورد.',
    },
    'interview_link': {
        'en': '{employer} is ready for your video interview for {job}. Tap to join from your phone, nothing to install: {url}',
        'ar': '{employer} جاهز لمقابلة الفيديو بتاعتك لوظيفة {job}. دوس على اللينك وادخل من موبايلك من غير ما تنزّل حاجة: {url}',
    },
    'ttl_interview_link': {'en': 'Your video interview is ready', 'ar': 'مقابلة الفيديو جاهزة'},
    'interview_pack': {
        'en': '{sender} sent you the interview of {name} for {job}: profile, recording, summary and scores.',
        'ar': '{sender} بعتلك مقابلة {name} لوظيفة {job}: البروفايل والتسجيل والملخص والتقييم.',
    },
    'ttl_interview_pack': {'en': 'Interview to review', 'ar': 'مقابلة محتاجة مراجعتك'},
    'interview_pack_open': {'en': 'Open the interview', 'ar': 'افتح المقابلة'},
    'interview_reminder': {
        'en': 'Reminder: your interview for {job} is {when}. {location}',
        'ar': 'تذكير: مقابلتك لوظيفة {job} {when}. {location}',
    },
    'job_alert': {
        'en': '{count} new job(s) match your alert "{name}": {titles}. Open JabJob to apply with your Vesume.',
        'ar': '{count} وظيفة جديدة مناسبة للتنبيه "{name}": {titles}. افتح JabJob وقدّم بالـ Vesume بتاعك.',
    },
    'invite': {
        'en': '{employer} watched your Vesume and invites you to apply for {job}: {url}',
        'ar': '{employer} شاف الـ Vesume بتاعك وبيدعوك تقدّم على {job}: {url}',
    },
    'boost_paid': {
        'en': 'Payment received. Your profile is featured until {until}: employers see you first.',
        'ar': 'الدفع وصل. البروفايل بتاعك مميّز لحد {until}: أصحاب الشغل هيشوفوك الأول.',
    },
    'team_invite': {
        'en': '{name} added you to the {company} hiring team on JabJob. Sign in with this phone: {url}',
        'ar': '{name} ضافك لفريق التوظيف بتاع {company} على JabJob. ادخل بالرقم ده: {url}',
    },
    'verified': {
        'en': 'Your company {company} is now verified on JabJob. Your jobs show the Verified badge.',
        'ar': 'شركتك {company} اتوثقت على JabJob. وظايفك هيظهر عليها علامة موثّق.',
    },
    'tomorrow_at': {'en': 'tomorrow at {time}', 'ar': 'بكرة الساعة {time}'},
    'today_at': {'en': 'today at {time}', 'ar': 'النهاردة الساعة {time}'},
    'on_at': {'en': 'on {date} at {time}', 'ar': 'يوم {date} الساعة {time}'},
}

LANGS = ('en', 'ar')


def lang_of(partner):
    lang = partner.jabjob_lang if partner else None
    return lang if lang in LANGS else 'en'


def text(kind, lang='en', **values):
    entry = TEXTS[kind]
    return entry.get(lang if lang in LANGS else 'en', entry['en']).format(**values).strip()


def local_tz():
    """Time zone people read times in (JABJOB_TZ, default Cairo)."""
    import os
    import pytz
    try:
        return pytz.timezone(os.environ.get('JABJOB_TZ') or 'Africa/Cairo')
    except pytz.UnknownTimeZoneError:
        return pytz.timezone('Africa/Cairo')


def when(dt, lang='en', now=None):
    """'today at 14:30', 'tomorrow at 09:00' or 'on Sun 7 Dec at 10:00', in local time.
    ``dt`` is a naive UTC datetime as Odoo stores it."""
    import datetime as _dt
    import pytz
    tz = local_tz()
    local = pytz.utc.localize(dt).astimezone(tz)
    today = pytz.utc.localize(now or _dt.datetime.utcnow()).astimezone(tz).date()
    time = local.strftime('%H:%M')
    if local.date() == today:
        return text('today_at', lang, time=time)
    if local.date() == today + _dt.timedelta(days=1):
        return text('tomorrow_at', lang, time=time)
    days_ar = ['الاتنين', 'التلات', 'الأربع', 'الخميس', 'الجمعة', 'السبت', 'الحد']
    if lang == 'ar':
        date = f'{days_ar[local.weekday()]} {local.day}/{local.month}'
    else:
        date = local.strftime('%a %-d %b')
    return text('on_at', lang, date=date, time=time)


# Closing the hire, email and connector messages (Wuzzuf gaps, Dec 2026).
TEXTS.update({
    'offer': {
        'en': '{employer} sent you a job offer for {job}: {pay}, starting {start}. Open JabJob to accept or decline.',
        'ar': '{employer} بعتلك عرض شغل لوظيفة {job}: {pay}، البداية {start}. افتح JabJob واقبل أو اعتذر.',
    },
    'offer_accepted': {
        'en': '{name} accepted your offer for {job}. They are now marked as hired.',
        'ar': '{name} وافق على عرضك لوظيفة {job}. اتسجل إنه اتعيّن.',
    },
    'offer_declined': {
        'en': '{name} declined your offer for {job}. {note}',
        'ar': '{name} اعتذر عن عرضك لوظيفة {job}. {note}',
    },
    'reschedule_asked': {
        'en': '{name} cannot make the {job} interview {when} and asked for another time. {note}',
        'ar': '{name} مش هيقدر يحضر مقابلة {job} {when} وطلب ميعاد تاني. {note}',
    },
    'odoo_pushed': {
        'en': '{name} was added as an employee in your Odoo.',
        'ar': '{name} اتضاف كموظف في Odoo بتاعك.',
    },
    'odoo_failed': {
        'en': 'Could not add {name} to your Odoo: {error}',
        'ar': 'ماقدرناش نضيف {name} على Odoo بتاعك: {error}',
    },
    'email_code_subject': {'en': 'Your JabJob code', 'ar': 'كود JabJob بتاعك'},
    'email_code': {
        'en': 'Your JabJob code is {code}. It expires in {minutes} minutes. If you did not ask for it, ignore this email.',
        'ar': 'كود JabJob بتاعك {code}. صالح لمدة {minutes} دقايق. لو ماطلبتوش تجاهل الإيميل ده.',
    },
    'email_receipt_subject': {'en': 'JabJob receipt {ref}', 'ar': 'إيصال JabJob {ref}'},
    'email_receipt': {
        'en': 'Thank you for your payment. Receipt {ref}: {item}, {amount} {currency}, paid on {date}. '
              'Company: {company}.',
        'ar': 'شكراً على الدفع. إيصال {ref}: {item}، {amount} {currency}، اتدفع يوم {date}. الشركة: {company}.',
    },
    'email_open_app': {'en': 'Open JabJob', 'ar': 'افتح JabJob'},
    'boost_free': {
        'en': 'Your profile is featured until {until}: employers see you first. It is free for candidates.',
        'ar': 'البروفايل بتاعك مميّز لحد {until}: أصحاب الشغل هيشوفوك الأول. مجاناً للمرشحين.',
    },
    'ttl_offer': {'en': 'You have a job offer', 'ar': 'عندك عرض شغل'},
    'ttl_offer_accepted': {'en': 'Offer accepted', 'ar': 'العرض اتقبل'},
    'ttl_offer_declined': {'en': 'Offer declined', 'ar': 'العرض اترفض'},
    'ttl_reschedule_asked': {'en': 'Interview time change asked', 'ar': 'طلب تغيير ميعاد مقابلة'},
    'ttl_odoo': {'en': 'Odoo', 'ar': 'Odoo'},
    'pay_tbd': {'en': 'pay to be agreed', 'ar': 'المرتب يتفق عليه'},
    'start_tbd': {'en': 'soon (date to be agreed)', 'ar': 'قريب (الميعاد يتفق عليه)'},
})


# Swipe-app moments (Tinder layout gaps, Dec 2026).
TEXTS.update({
    'super_apply': {
        'en': '{name} super applied to {job}. They starred this job as their top pick.',
        'ar': '{name} قدّم Super على {job}. اختار الوظيفة دي كأول اختيار ليه.',
    },
    'invite_accepted': {
        'en': '{name} accepted your invitation and applied to {job}. It is a match.',
        'ar': '{name} قبل دعوتك وقدّم على {job}. ده ماتش.',
    },
    'ttl_super_apply': {'en': 'Super apply', 'ar': 'تقديم Super'},
    'ttl_invite_accepted': {'en': 'It is a match', 'ar': 'ده ماتش'},
})


# Viral loop: referral rewards (growth plan, Dec 2026).
TEXTS.update({
    'ref_reward_days': {
        'en': '{name} joined JabJob with your link. You got {days} featured days: employers see you first '
              'until {until}.',
        'ar': '{name} دخل JabJob من اللينك بتاعك. كسبت {days} يوم تمييز: أصحاب الشغل هيشوفوك الأول لحد {until}.',
    },
    'ref_reward_unlocks': {
        'en': '{name} joined JabJob with your link and opened a job. You got {n} extra shortlists.',
        'ar': '{name} دخل JabJob من اللينك بتاعك ونزّل وظيفة. كسبت {n} ترشيحات زيادة.',
    },
    'ref_welcome_unlocks': {
        'en': 'Welcome to JabJob. You joined with a friend\'s link, so you got {n} extra shortlists.',
        'ar': 'أهلاً بيك في JabJob. دخلت من لينك صاحبك، فكسبت {n} ترشيحات زيادة.',
    },
    'ref_reward_month': {
        'en': '{name} joined JabJob with your link and chose a plan. You got a free month of {plan}, '
              'until {until}.',
        'ar': '{name} دخل JabJob من اللينك بتاعك واشترك في باقة. كسبت شهر مجاني من {plan}، لحد {until}.',
    },
    'ttl_referral': {'en': 'Referral reward', 'ar': 'مكافأة دعوة'},
})


# Closing every loop of the workflow (Dec 2026).
TEXTS.update({
    'employer_hidden': {'en': 'Confidential company', 'ar': 'شركة سرية'},
    'questions_more_time': {
        'en': 'You have more time for {job}: please answer {count} short video questions within {hours} hours.',
        'ar': 'معاك وقت زيادة لوظيفة {job}: جاوب على {count} أسئلة بفيديو قصير خلال {hours} ساعة.',
    },
    'questions_reminder': {
        'en': 'Reminder: your video answers for {job} are still waiting. The deadline is {when}.',
        'ar': 'تذكير: إجاباتك بالفيديو لوظيفة {job} لسه مستنية. آخر ميعاد {when}.',
    },
    'no_answers': {
        'en': '{name} did not answer the video questions for {job} in time. You can give more time or move on.',
        'ar': '{name} ماجاوبش على أسئلة الفيديو لوظيفة {job} في الميعاد. تقدر تديله وقت زيادة أو تكمّل مع غيره.',
    },
    'new_times': {
        'en': 'New interview times are open for {job}. Open JabJob to choose one.',
        'ar': 'فيه مواعيد مقابلات جديدة لوظيفة {job}. افتح JabJob واختار ميعاد.',
    },
    'slots_needed': {
        'en': 'All interview times for {job} are taken and {n} more are waiting. Add more times.',
        'ar': 'كل مواعيد المقابلات لوظيفة {job} اتحجزت، ولسه {n} مستنيين. ضيف مواعيد تانية.',
    },
    'job_filled': {
        'en': '{job} is filled: {n} hired. We closed it to new applicants. Let the others know from the job page.',
        'ar': 'وظيفة {job} اكتملت: اتعيّن {n}. قفلناها على المتقدمين الجداد. بلّغ الباقيين من صفحة الوظيفة.',
    },
    'verify_rejected': {
        'en': 'We could not verify {company} with the papers you sent. Send them again so your jobs can go live.',
        'ar': 'ماقدرناش نوثّق {company} بالورق اللي بعتّه. ابعته تاني عشان وظايفك تتنشر.',
    },
    'ttl_verify_rejected': {'en': 'Company papers needed', 'ar': 'محتاجين ورق الشركة'},
    'ttl_questions_reminder': {'en': 'Your answers are due soon', 'ar': 'ميعاد إجاباتك قرّب'},
    'ttl_no_answers': {'en': 'No answers in time', 'ar': 'مفيش إجابات في الميعاد'},
    'ttl_slots_needed': {'en': 'Add interview times', 'ar': 'ضيف مواعيد مقابلات'},
    'ttl_job_filled': {'en': 'Position filled', 'ar': 'الوظيفة اكتملت'},
})
