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
        'en': 'Your round 2 interview for {job} is booked for {when} (UTC). {location}',
        'ar': 'مقابلة المرحلة التانية لوظيفة {job} اتحجزت يوم {when} (بتوقيت UTC). {location}',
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
    'employer_fallback': {'en': 'the employer', 'ar': 'صاحب الشغل'},
    'employer_fallback_cap': {'en': 'An employer', 'ar': 'صاحب شغل'},
}

LANGS = ('en', 'ar')


def lang_of(partner):
    lang = partner.jabjob_lang if partner else None
    return lang if lang in LANGS else 'en'


def text(kind, lang='en', **values):
    entry = TEXTS[kind]
    return entry.get(lang if lang in LANGS else 'en', entry['en']).format(**values).strip()
