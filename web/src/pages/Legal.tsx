import { Link } from 'react-router-dom';
import { useI18n } from '../i18n';

// Privacy policy and terms, in English and Arabic (the page follows the app language). Linked from the
// app stores' listings (required), sign-up and the Account page. Written for Egypt's Personal Data
// Protection Law (151/2020) and its 2025 executive regulations; to be reviewed by a local lawyer.
// Keep in step with what the code does: consents and retention periods live in
// addons/jabjob/models/privacy.py (POLICY_VERSION, CONSENT_TEXTS, RETENTION_DEFAULTS). A material change
// here needs a new POLICY_VERSION so everyone is asked to agree again.
const CONTACT = 'support@jabjobs.com';
const UPDATED_EN = '22 December 2026';
const UPDATED_AR = '22 ديسمبر 2026';

function LangSwitch() {
  const { lang, setLang } = useI18n();
  return (
    <button className="link small" onClick={() => setLang(lang === 'ar' ? 'en' : 'ar')}>
      {lang === 'ar' ? 'English' : 'عربي'}
    </button>
  );
}

const mail = <a href={`mailto:${CONTACT}`}>{CONTACT}</a>;

export function Privacy() {
  const { lang } = useI18n();
  return lang === 'ar' ? <PrivacyAr /> : <PrivacyEn />;
}

function PrivacyEn() {
  return (
    <div className="page legal">
      <h2>Privacy policy</h2>
      <p className="muted small">Last updated {UPDATED_EN} · <LangSwitch /></p>
      <p>JabJob is a hiring app: people looking for work show their skills in short videos instead of a CV, and
        employers shortlist them. This policy explains what personal data we collect, why, on what legal basis, who
        receives it, how long we keep it and how you use your rights under Egypt's Personal Data Protection Law
        No. 151 of 2020.</p>

      <h3>Who is responsible</h3>
      <p>JabJob (jabjobs.com) is the controller of the data in the app. Our data protection contact handles
        privacy questions and requests: {mail}.</p>

      <h3>What we collect</h3>
      <ul>
        <li><b>Account:</b> phone number, name, app language, and an email if you add one.</li>
        <li><b>Candidates:</b> your videos (Vesumes, proof clips and video answers), the scripts you type or dictate,
          your photo, headline, roles, skills, languages, area, availability, expected pay, career level, work
          history, education, nationality and military status (when you give them), and your applications.
          For casting roles only, the casting details you choose to add (such as playing age, height and look).</li>
        <li><b>Employers:</b> your company name and details, commercial register number for verification, the jobs
          you create (including the chat with the job assistant), your swipes, labels, scorecards and notes on
          candidates, your team, and your plan and payments.</li>
        <li><b>People invited from a CV:</b> when an employer uploads a CV it already holds, we read the name and email in
          it on our own server, do not keep the file, and send one invitation email for the employer. Every such email
          has a link to stop them, and then we keep only a fingerprint of the address so nobody can invite it again.</li>
        <li><b>Messages:</b> chats between candidates and employers, and copies of the WhatsApp or SMS messages we send you.</li>
        <li><b>Technical:</b> IP address when you ask for a sign-in code (to stop abuse), push notification tokens,
          app events (such as "opened a job link"), and crash reports. We do not use advertising trackers.</li>
      </ul>
      <p>Your videos show your face and voice. We do not use them to recognise or identify you (no face or voice
        recognition) and we do not collect religion, health or criminal records. Please do not include them in
        videos.</p>

      <h3>Why we use it, and the legal basis</h3>
      <ul>
        <li><b>To run your account and the hiring service</b> (show published Vesumes to employers hiring for matching
          roles, send applications and video answers to the employer who asked, book interviews): your consent,
          given when you sign up, and our agreement with you (the Terms).</li>
        <li><b>To send sign-in codes and hiring updates</b> by WhatsApp, SMS, email or push: needed for the service.</li>
        <li><b>To keep JabJob safe</b> (stop fake jobs, abuse and fraud, review reports): our legitimate interest and
          legal duties.</li>
        <li><b>News and offers</b>: only if you said yes. You can stop at any time in Account, Privacy and your data.</li>
        <li><b>Payments and tax records</b>: legal obligation.</li>
      </ul>
      <p>A candidate's phone number is shared with an employer only after the employer invites them to a round 2
        interview.</p>

      <h3>AI</h3>
      <p>We use AI only for communication: transcripts and captions, tidying a script you wrote (in your own words,
        never adding facts), skill tag suggestions, spoken language and delivery hints, and drafting job cards. AI
        never judges faces, emotions, personality or appearance, and never accepts or rejects anyone. A person
        always decides.</p>

      <h3>Who receives your data</h3>
      <ul>
        <li><b>Employers</b> using JabJob, as described above. An employer that receives your data is responsible for
          using it only to hire for its job.</li>
        <li><b>Service providers</b> that process data for us under contract: our cloud server and video storage
          provider; WhatsApp message gateway and SMS provider; Anthropic (USA, job assistant and script tidying);
          a speech-to-text provider (captions and dictation); Google Firebase and Apple (push notifications);
          Sentry (USA, crash reports); Paymob (Egypt, card and wallet payments; we never see full card numbers);
          and our backup storage provider.</li>
        <li><b>Authorities</b>, only when the law requires it.</li>
      </ul>
      <p>We do not sell your data.</p>

      <h3>Data sent outside Egypt</h3>
      <p>Several of the providers above are located or store data outside Egypt (including our server and the
        USA-based AI, push and crash-report services). We transfer data abroad only with your consent, to the
        providers listed, for the purposes above, under contracts that require them to protect it, and in line with
        the transfer rules of the Personal Data Protection Center.</p>

      <h3>How long we keep it</h3>
      <ul>
        <li>Account and profile: while you use JabJob. Accounts not used for 2 years are deleted, after a warning 30 days before.</li>
        <li>Vesumes and proof clips: until you delete them or your account.</li>
        <li>Video answers to an employer: 1 year after the job closes, then deleted.</li>
        <li>Name and email of people invited from a CV: 90 days (7 days if the invitation was never sent).</li>
        <li>In-app notifications: 6 months. Copies of WhatsApp and SMS messages: 6 months.</li>
        <li>Sign-in codes and the IP address that asked for them: 7 days.</li>
        <li>App events: about 13 months.</li>
        <li>Payment records: as long as tax law requires.</li>
        <li>Records of your consents and privacy requests: 5 years after your account ends, as proof.</li>
        <li>Backups: overwritten within 30 days.</li>
      </ul>
      <p>When you delete your account, your videos are deleted from storage, your profile is removed, and your name
        and phone number are removed from applications. Messages you sent in chats stay in that conversation under
        "Deleted user".</p>

      <h3>Your rights</h3>
      <p>You can: know what data we hold and get a copy; correct it; delete it; withdraw your consent; object to or
        limit a use of it; and be told if a breach affects you. Most of this is in the app under{' '}
        <Link to="/account/privacy">Account, Privacy and your data</Link> (download your data, change consents, send a
        request) and Account, Delete account. Or write to {mail}. We answer within 6 working days. If you are not
        satisfied, you can complain to Egypt's Personal Data Protection Center.</p>

      <h3>Security and breaches</h3>
      <p>Data travels encrypted (HTTPS), sign-in codes are stored only in hashed form, and access to the back office is
        limited to staff who need it. If a breach affects your data, we notify the Personal Data Protection Center
        within 72 hours and tell you within 3 working days.</p>

      <h3>Age</h3>
      <p>JabJob is for people aged 18 and over.</p>

      <h3>Changes</h3>
      <p>When we change this policy in a way that matters, the app asks you to read and agree again before you
        continue.</p>
      <p><Link to="/terms">Terms of use</Link></p>
    </div>
  );
}

function PrivacyAr() {
  return (
    <div className="page legal" dir="rtl" lang="ar">
      <h2>سياسة الخصوصية</h2>
      <p className="muted small">آخر تحديث {UPDATED_AR} · <LangSwitch /></p>
      <p>JabJob تطبيق توظيف: الباحثون عن عمل يعرضون مهاراتهم في فيديوهات قصيرة بدل السيرة الذاتية، وأصحاب العمل
        يختارون منهم. توضح هذه السياسة البيانات الشخصية التي نجمعها، ولماذا، وعلى أي أساس قانوني، ومن يستلمها، ومدة
        الاحتفاظ بها، وكيف تمارس حقوقك وفق قانون حماية البيانات الشخصية المصري رقم 151 لسنة 2020.</p>

      <h3>المسؤول عن البيانات</h3>
      <p>JabJob (jabjobs.com) هو المتحكم في البيانات داخل التطبيق. مسؤول حماية البيانات يتلقى أسئلة وطلبات
        الخصوصية على: {mail}.</p>

      <h3>البيانات التي نجمعها</h3>
      <ul>
        <li><b>الحساب:</b> رقم الموبايل، الاسم، لغة التطبيق، والبريد الإلكتروني لو أضفته.</li>
        <li><b>الباحثون عن عمل:</b> فيديوهاتك (الفيزيوم ومقاطع إثبات المهارة وإجابات الفيديو)، النصوص التي تكتبها أو
          تمليها، صورتك، العنوان التعريفي، الوظائف والمهارات واللغات والمنطقة والتفرغ والراتب المتوقع والمستوى المهني
          والخبرات والتعليم والجنسية وموقف التجنيد (لو أدخلتها)، وطلبات التقديم. وفي أدوار التمثيل فقط: بيانات
          الكاستينج التي تختار إضافتها (مثل السن الظاهر والطول والشكل).</li>
        <li><b>أصحاب العمل:</b> اسم الشركة وبياناتها، رقم السجل التجاري للتوثيق، الوظائف التي تنشئها (ومنها المحادثة مع
          مساعد الوظائف)، السحب يمين وشمال والتصنيفات والتقييمات والملاحظات على المرشحين، فريقك، وخطتك ومدفوعاتك.</li>
        <li><b>المدعوون من سيرة ذاتية:</b> عندما يرفع صاحب العمل سيرة ذاتية موجودة لديه، نقرأ منها الاسم والبريد الإلكتروني
          على خادمنا ولا نحتفظ بالملف، ونرسل دعوة واحدة نيابة عنه. في كل رسالة رابط لإيقاف الدعوات، وبعدها نحتفظ
          ببصمة مشفرة للعنوان فقط حتى لا يدعوه أحد مرة أخرى.</li>
        <li><b>الرسائل:</b> المحادثات بين المرشحين وأصحاب العمل، ونسخ رسائل واتساب والرسائل القصيرة التي نرسلها لك.</li>
        <li><b>بيانات تقنية:</b> عنوان IP عند طلب كود الدخول (لمنع إساءة الاستخدام)، رموز الإشعارات، أحداث استخدام
          التطبيق، وتقارير الأعطال. لا نستخدم أدوات تتبع إعلانية.</li>
      </ul>
      <p>فيديوهاتك تُظهر وجهك وصوتك. لا نستخدمها للتعرف عليك أو تحديد هويتك (لا تعرّف على الوجه أو الصوت)، ولا نجمع
        بيانات عن الدين أو الصحة أو السوابق الجنائية. من فضلك لا تذكرها في الفيديوهات.</p>

      <h3>لماذا نستخدمها والأساس القانوني</h3>
      <ul>
        <li><b>لتشغيل حسابك وخدمة التوظيف</b> (عرض الفيزيوم المنشور على أصحاب العمل الذين يوظفون لوظائف مناسبة، وإرسال
          الطلبات وإجابات الفيديو لصاحب العمل الذي سأل، وحجز المقابلات): موافقتك عند التسجيل، واتفاقنا معك (شروط الاستخدام).</li>
        <li><b>لإرسال أكواد الدخول وتحديثات التوظيف</b> عبر واتساب أو الرسائل القصيرة أو البريد أو الإشعارات: لازم للخدمة.</li>
        <li><b>للحفاظ على أمان JabJob</b> (منع الوظائف الوهمية والإساءة والاحتيال ومراجعة البلاغات): مصلحتنا المشروعة والتزاماتنا القانونية.</li>
        <li><b>الأخبار والعروض</b>: فقط لو وافقت، وتقدر توقفها في أي وقت من الحساب، الخصوصية وبياناتك.</li>
        <li><b>سجلات الدفع والضرائب</b>: التزام قانوني.</li>
      </ul>
      <p>لا يظهر رقم موبايل المرشح لصاحب العمل إلا بعد أن يدعوه لمقابلة الجولة الثانية.</p>

      <h3>الذكاء الاصطناعي</h3>
      <p>نستخدم الذكاء الاصطناعي للتواصل فقط: التفريغ والترجمة النصية، وترتيب نص كتبته أنت (بكلماتك ودون إضافة
        معلومات)، واقتراح المهارات، وملاحظات عن اللغة وطريقة الكلام، وصياغة بطاقات الوظائف. لا يحكم الذكاء الاصطناعي
        على الوجوه أو المشاعر أو الشخصية أو المظهر، ولا يقبل أو يرفض أحدًا. القرار دائمًا لإنسان.</p>

      <h3>من يستلم بياناتك</h3>
      <ul>
        <li><b>أصحاب العمل</b> على JabJob كما هو موضح أعلاه، وصاحب العمل مسؤول عن استخدام بياناتك للتوظيف في وظيفته فقط.</li>
        <li><b>مقدمو الخدمة</b> الذين يعالجون البيانات لحسابنا بعقود: مزود الخادم السحابي وتخزين الفيديو؛ بوابة رسائل
          واتساب ومزود الرسائل القصيرة؛ Anthropic (الولايات المتحدة، مساعد الوظائف وترتيب النصوص)؛ مزود تحويل الكلام
          إلى نص (الترجمة النصية والإملاء)؛ Google Firebase وApple (الإشعارات)؛ Sentry (الولايات المتحدة، تقارير
          الأعطال)؛ Paymob (مصر، الدفع بالكارت والمحفظة، ولا نرى رقم الكارت كاملًا)؛ ومزود تخزين النسخ الاحتياطية.</li>
        <li><b>الجهات الرسمية</b> فقط عندما يلزم القانون بذلك.</li>
      </ul>
      <p>لا نبيع بياناتك.</p>

      <h3>نقل البيانات خارج مصر</h3>
      <p>عدد من مقدمي الخدمة المذكورين يقع أو يخزن البيانات خارج مصر (منهم خادمنا وخدمات الذكاء الاصطناعي والإشعارات
        وتقارير الأعطال في الولايات المتحدة). لا ننقل البيانات للخارج إلا بموافقتك، وللمقدمين المذكورين، وللأغراض
        الموضحة، بعقود تلزمهم بحمايتها، ووفق قواعد النقل الصادرة عن مركز حماية البيانات الشخصية.</p>

      <h3>مدة الاحتفاظ</h3>
      <ul>
        <li>الحساب والملف الشخصي: طوال استخدامك لـ JabJob. الحسابات غير المستخدمة لمدة سنتين تُحذف بعد تنبيه قبلها بـ 30 يومًا.</li>
        <li>الفيزيوم ومقاطع إثبات المهارة: حتى تحذفها أو تحذف حسابك.</li>
        <li>إجابات الفيديو لصاحب العمل: سنة بعد إغلاق الوظيفة ثم تُحذف.</li>
        <li>اسم وبريد المدعوين من سيرة ذاتية: 90 يومًا (7 أيام لو لم تُرسل الدعوة).</li>
        <li>إشعارات التطبيق: 6 أشهر. نسخ رسائل واتساب والرسائل القصيرة: 6 أشهر.</li>
        <li>أكواد الدخول وعنوان IP الذي طلبها: 7 أيام.</li>
        <li>أحداث استخدام التطبيق: حوالي 13 شهرًا.</li>
        <li>سجلات الدفع: المدة التي يتطلبها قانون الضرائب.</li>
        <li>سجلات موافقاتك وطلبات الخصوصية: 5 سنوات بعد انتهاء حسابك، كإثبات.</li>
        <li>النسخ الاحتياطية: يُكتب فوقها خلال 30 يومًا.</li>
      </ul>
      <p>عند حذف حسابك تُحذف فيديوهاتك من التخزين، ويُزال ملفك الشخصي، ويُزال اسمك ورقمك من طلبات التقديم. الرسائل
        التي أرسلتها في المحادثات تبقى في المحادثة باسم "مستخدم محذوف".</p>

      <h3>حقوقك</h3>
      <p>من حقك: معرفة البيانات التي نحتفظ بها والحصول على نسخة منها؛ تصحيحها؛ حذفها؛ سحب موافقتك؛ الاعتراض على
        استخدام معين لها أو تقييده؛ وإبلاغك لو تأثرت بياناتك باختراق. أغلب هذا موجود في التطبيق في{' '}
        <Link to="/account/privacy">الحساب، الخصوصية وبياناتك</Link> (تنزيل بياناتك، تغيير الموافقات، إرسال طلب) وفي
        الحساب، حذف الحساب. أو راسلنا على {mail}. نرد خلال 6 أيام عمل. ولو لم تكن راضيًا، تقدر تقدم شكوى لمركز حماية
        البيانات الشخصية في مصر.</p>

      <h3>الأمان والاختراقات</h3>
      <p>البيانات تنتقل مشفرة (HTTPS)، وأكواد الدخول تُخزن مشفرة بشكل لا يمكن عكسه، والوصول لنظام الإدارة مقصور على
        الموظفين الذين يحتاجونه. لو حدث اختراق يمس بياناتك، نبلغ مركز حماية البيانات الشخصية خلال 72 ساعة ونبلغك
        خلال 3 أيام عمل.</p>

      <h3>السن</h3>
      <p>JabJob مخصص لمن عمرهم 18 سنة فأكثر.</p>

      <h3>التعديلات</h3>
      <p>لو غيرنا هذه السياسة تغييرًا مهمًا، سيطلب منك التطبيق قراءتها والموافقة عليها مرة أخرى قبل أن تكمل.</p>
      <p><Link to="/terms">شروط الاستخدام</Link></p>
    </div>
  );
}

export function Terms() {
  const { lang } = useI18n();
  return lang === 'ar' ? <TermsAr /> : <TermsEn />;
}

function TermsEn() {
  return (
    <div className="page legal">
      <h2>Terms of use</h2>
      <p className="muted small">Last updated {UPDATED_EN} · <LangSwitch /></p>
      <ul>
        <li>You must be 18 or older. Use your own phone number and real information. One account per person.</li>
        <li>Candidates: post only videos of yourself. Do not include other people's personal data, nudity, hate or
          anything illegal. Do not share religion, health or criminal records in videos. We may remove videos that
          break these rules.</li>
        <li>Employers: post only real jobs that you are hiring for, and complete company verification when asked. Do
          not ask candidates for money. Use candidates' videos, answers and contact details only to hire for your job:
          do not download, copy, share or sell them, and delete any copy you keep once the hiring is over. You are
          responsible for the personal data you receive under Egypt's Personal Data Protection Law. Do not choose or
          reject people because of religion, gender, age or appearance, except for casting and modelling roles that
          JabJob has approved.</li>
        <li>Zero tolerance: JabJob does not allow objectionable content or abusive users. Anyone can report a
          video, a job or a person (the Report link, or the ⋮ menu in a chat), and anyone can block a conversation.
          Our team reviews every report within 24 hours, removes content that breaks these terms and bans the
          account that posted it.</li>
        <li>AI hints help with communication only. Hiring decisions are yours.</li>
        <li>Your data is handled as the <Link to="/privacy">Privacy policy</Link> says. You can delete your account at
          any time in the app (Account, then Delete account). This removes your profile and videos.</li>
        <li>Paid plans renew only when you pay again. You can ask for a refund within 14 days if you have not
          used the plan. Prices are in Egyptian pounds unless shown otherwise.</li>
        <li>We may suspend accounts that break these terms. These terms are governed by the laws of Egypt.
          Questions: {mail}.</li>
      </ul>
      <p><Link to="/privacy">Privacy policy</Link></p>
    </div>
  );
}

function TermsAr() {
  return (
    <div className="page legal" dir="rtl" lang="ar">
      <h2>شروط الاستخدام</h2>
      <p className="muted small">آخر تحديث {UPDATED_AR} · <LangSwitch /></p>
      <ul>
        <li>لازم يكون عمرك 18 سنة أو أكثر. استخدم رقم موبايلك وبيانات حقيقية. حساب واحد لكل شخص.</li>
        <li>الباحثون عن عمل: انشر فيديوهات لنفسك فقط. لا تضع بيانات شخصية لغيرك أو عري أو كراهية أو أي شيء مخالف
          للقانون، ولا تذكر الدين أو الحالة الصحية أو السوابق في الفيديوهات. يحق لنا حذف الفيديوهات المخالفة.</li>
        <li>أصحاب العمل: انشر وظائف حقيقية فقط تقوم بالتوظيف لها، وأكمل توثيق الشركة عند الطلب. لا تطلب من المرشحين
          أي أموال. استخدم فيديوهات المرشحين وإجاباتهم وبيانات تواصلهم للتوظيف في وظيفتك فقط: لا تنزلها أو تنسخها أو
          تشاركها أو تبيعها، واحذف أي نسخة احتفظت بها بعد انتهاء التوظيف. أنت مسؤول عن البيانات الشخصية التي تستلمها
          وفق قانون حماية البيانات الشخصية المصري. لا تختار أو ترفض أحدًا بسبب الدين أو النوع أو السن أو المظهر، إلا في
          أدوار التمثيل وعرض الأزياء التي وافق عليها JabJob.</li>
        <li>عدم تسامح مطلق: JabJob لا يسمح بالمحتوى المسيء أو المستخدمين المسيئين. أي شخص يقدر يبلّغ عن فيديو أو وظيفة
          أو شخص (رابط بلّغ، أو قائمة ⋮ في المحادثة)، وأي شخص يقدر يحظر محادثة. فريقنا يراجع كل بلاغ خلال 24 ساعة،
          ويحذف المحتوى المخالف ويوقف الحساب الذي نشره.</li>
        <li>ملاحظات الذكاء الاصطناعي للمساعدة في التواصل فقط. قرار التوظيف لك.</li>
        <li>نتعامل مع بياناتك كما توضح <Link to="/privacy">سياسة الخصوصية</Link>. تقدر تحذف حسابك في أي وقت من التطبيق
          (الحساب، ثم حذف الحساب)، وهذا يحذف ملفك وفيديوهاتك.</li>
        <li>الخطط المدفوعة لا تتجدد إلا عند الدفع مرة أخرى. تقدر تطلب استرداد المبلغ خلال 14 يومًا لو لم تستخدم الخطة.
          الأسعار بالجنيه المصري ما لم يُذكر غير ذلك.</li>
        <li>يحق لنا إيقاف الحسابات المخالفة لهذه الشروط. تخضع هذه الشروط لقوانين جمهورية مصر العربية. للاستفسار: {mail}.</li>
      </ul>
      <p><Link to="/privacy">سياسة الخصوصية</Link></p>
    </div>
  );
}

// Support page: the App Store "Support URL" and Play "website" point here. English and Arabic on one page,
// because the store listings link one URL for both languages. Mentions no prices or purchases (store rules).
export function Support() {
  return (
    <div className="page legal">
      <h2>JabJob support</h2>
      <p>Write to <a href={`mailto:${CONTACT}`}>{CONTACT}</a>. We answer within one working day.</p>
      <h3>Common questions</h3>
      <ul>
        <li><b>I did not get my sign-in code.</b> Codes come by WhatsApp first, then SMS. Check the number and country
          code, wait one minute and tap Send code again. After 5 tries in an hour, wait an hour.</li>
        <li><b>The camera or microphone does not work.</b> Allow JabJob to use the camera and microphone in your
          phone's Settings, then open the app again.</li>
        <li><b>How do I delete a video?</b> Profile, then My Vesumes, then Delete. Answers you sent to an employer
          are deleted with your account.</li>
        <li><b>How do I report a person, a job or a video?</b> Tap Report on the video or job, or the ⋮ menu in a
          chat (Report or Block). We review every report within 24 hours.</li>
        <li><b>How do I delete my account?</b> In the app: <Link to="/account">Account</Link>, then Delete account.
          Your profile and videos are removed.</li>
      </ul>
      <p><Link to="/privacy">Privacy policy</Link> · <Link to="/terms">Terms of use</Link></p>

      <div dir="rtl" lang="ar" style={{ marginTop: 32 }}>
        <h2>الدعم</h2>
        <p>ابعتلنا على <a href={`mailto:${CONTACT}`}>{CONTACT}</a>. بنرد خلال يوم عمل.</p>
        <ul>
          <li><b>الكود ما وصلش؟</b> الكود بيوصل على واتساب الأول وبعدين رسالة SMS. اتأكد من الرقم وكود الدولة، استنى
            دقيقة ودوس "ابعت الكود" تاني. بعد 5 محاولات في الساعة استنى ساعة.</li>
          <li><b>الكاميرا أو المايك مش شغالين؟</b> اسمح للتطبيق يستخدم الكاميرا والمايك من إعدادات الموبايل وافتح
            التطبيق تاني.</li>
          <li><b>أمسح فيديو إزاي؟</b> البروفايل، فيديوهاتي، امسح.</li>
          <li><b>أبلّغ عن حد أو وظيفة أو فيديو إزاي؟</b> دوس "بلّغ" على الفيديو أو الوظيفة، أو قايمة ⋮ في الشات
            (بلّغ أو بلوك). بنراجع كل بلاغ خلال 24 ساعة.</li>
          <li><b>أمسح حسابي إزاي؟</b> من التطبيق: الحساب، امسح الحساب. البروفايل والفيديوهات بيتمسحوا.</li>
        </ul>
      </div>
    </div>
  );
}
