"""Writes the store listing texts in fastlane layout (store/metadata/...) and checks every store limit.
   python3 store/tools/metadata.py      (fails if a text is too long)"""
import os, sys
ROOT = os.path.join(os.path.dirname(__file__), '..', 'metadata')

URLS = dict(privacy_url='https://app.jabjobs.com/privacy', support_url='https://app.jabjobs.com/support',
            marketing_url='https://jabjobs.com')

DESC_EN = """JabJob replaces the CV with a short video. Show what you can do in one minute, and get hired faster.

LOOKING FOR A JOB?
• Record a one-minute video about your skills ("Vesume"). A teleprompter shows your script while you record, so you never forget what to say.
• Pick the roles you want: front desk, guest relations, call centre, sales, retail, cashier, waiter, barista, events and more.
• Swipe through jobs near you and apply with one tap. No CV, no long forms.
• When an employer shortlists you, answer their questions on video, right from your phone.
• Book your interview time in the app and chat with the employer.
• Delete any video at any time.

HIRING?
• Describe the job in a chat. JabJob writes the job card and the interview questions for you.
• Swipe through candidates' videos: right to shortlist, left to pass.
• Shortlisted candidates answer your questions on video, so you only meet the best people.
• Share your job link on WhatsApp or social media, or with a QR code.
• Follow every candidate in your hiring pipeline, plan interviews and invite your team.

SAFE AND FAIR
• Your phone number is shared with an employer only when they invite you to an interview.
• Every video, job and chat can be reported, and chats can be blocked. Our team reviews reports within 24 hours.
• AI helps with communication only: captions, transcripts and hints. It never judges faces or appearance. A person always decides.

JabJob works in English and Arabic. Made for Egypt and the UAE. For people aged 18 and over."""

DESC_AR = """JabJob بيغيّر السي في بفيديو قصير. ورّي اللي تقدر تعمله في دقيقة، واتعيّن أسرع.

بتدوّر على شغل؟
• صوّر فيديو دقيقة عن مهاراتك (Vesume). الملقّن بيعرض كلامك قدامك وانت بتسجّل، فمش هتنسى حاجة.
• اختار الوظايف اللي تناسبك: استقبال، علاقات ضيوف، كول سنتر، مبيعات، محلات، كاشير، ويتر، باريستا، إيفنتات وغيرها.
• اسحب على الوظايف القريبة منك وقدّم بضغطة. من غير سي في ومن غير استمارات طويلة.
• لما صاحب الشغل يختارك، جاوب على أسئلته بالفيديو من موبايلك.
• احجز ميعاد المقابلة من التطبيق واتكلم مع صاحب الشغل.
• تقدر تمسح أي فيديو في أي وقت.

بتعيّن؟
• اكتب الوظيفة في شات، وJabJob يكتبلك إعلان الوظيفة وأسئلة المقابلة.
• قلّب في فيديوهات المرشحين: يمين للقايمة المختصرة، شمال للرفض.
• المرشحين اللي اخترتهم بيجاوبوا على أسئلتك بالفيديو، فتقابل الأحسن بس.
• شارك لينك الوظيفة على واتساب والسوشيال ميديا أو بكود QR.
• تابع كل مرشح في مراحل التعيين، ونظّم المقابلات، وضيف فريقك.

أمان وعدل
• رقم موبايلك مش بيوصل لصاحب الشغل غير لما يعزمك على مقابلة.
• أي فيديو أو وظيفة أو شات تقدر تبلّغ عنه، وتقدر تعمل بلوك في الشات. فريقنا بيراجع البلاغات خلال 24 ساعة.
• الذكاء الاصطناعي بيساعد في التواصل بس: ترجمة وكتابة الكلام وملاحظات. عمره ما بيحكم على الشكل، والقرار دايمًا لإنسان.

JabJob بالعربي والإنجليزي، معمول لمصر والإمارات. للي عندهم 18 سنة أو أكتر."""

APPLE = {
  'en-US': dict(name='JabJob: No CV Jobs', subtitle='Video resumes. Hire by swipe.',
    promotional_text='No CV needed. Record a one-minute video with a teleprompter, swipe through jobs near you, and answer interview questions on camera.',
    keywords='hiring,video resume,recruitment,vacancy,career,employer,interview,Egypt,Dubai,receptionist,hotel',
    description=DESC_EN, release_notes='First release of JabJob: video resumes, job swipe, video interview questions and interview booking.'),
  'ar-SA': dict(name='JabJob: شغل من غير سي في', subtitle='فيديو بدل السي في. عيّن بسحبة',
    promotional_text='من غير سي في. صوّر فيديو دقيقة ومعاك ملقّن، اسحب على الوظايف القريبة منك، وجاوب على أسئلة المقابلة بالفيديو.',
    keywords='وظائف,وظيفة,توظيف,فيديو,مقابلة,سيرة ذاتية,مصر,دبي,الإمارات,استقبال,مبيعات,فندق,كول سنتر',
    description=DESC_AR, release_notes='أول إصدار من JabJob: فيديو بدل السي في، سحب الوظايف، أسئلة المقابلة بالفيديو وحجز المقابلة.'),
}
APPLE_LIMITS = dict(name=30, subtitle=30, promotional_text=170, keywords=100, description=4000, release_notes=4000)

GOOGLE = {
  'en-US': dict(title='JabJob: No CV Jobs', short_description='No CV. Show your skill in a one-minute video and get hired faster.',
    full_description=DESC_EN),
  'ar': dict(title='JabJob: شغل من غير سي في', short_description='من غير سي في. ورّي مهارتك في فيديو دقيقة واتعيّن أسرع.',
    full_description=DESC_AR),
}
GOOGLE_LIMITS = dict(title=30, short_description=80, full_description=4000)

bad = []
for store, data, limits in (('apple', APPLE, APPLE_LIMITS), ('google', GOOGLE, GOOGLE_LIMITS)):
    for loc, fields in data.items():
        d = os.path.join(ROOT, store, loc); os.makedirs(d, exist_ok=True)
        if store == 'apple': fields = {**fields, **URLS}
        for k, v in fields.items():
            if k in limits and len(v) > limits[k]: bad.append(f'{store}/{loc}/{k}: {len(v)} > {limits[k]}')
            if k == 'keywords' and ', ' in v: bad.append(f'{store}/{loc}/keywords: no space after commas')
            open(os.path.join(d, k + '.txt'), 'w').write(v + '\n')
        print(store, loc, {k: f'{len(v)}/{limits[k]}' for k, v in fields.items() if k in limits})
if bad: print('TOO LONG:', *bad, sep='\n'); sys.exit(1)
