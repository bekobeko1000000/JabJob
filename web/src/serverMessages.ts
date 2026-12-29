// The server answers in English. In Arabic, the messages a candidate can meet are shown in Arabic;
// anything not listed stays as the server wrote it.
const AR: Record<string, string> = {
  'Wrong or expired code.': 'الكود غلط أو وقته خلص.',
  'Too many codes requested. Please wait a while and try again.': 'طلبت أكواد كتير. استنى شوية وجرّب تاني.',
  'Enter your phone number.': 'اكتب رقم موبايلك.',
  'That phone number does not look right.': 'رقم الموبايل ده شكله مش صح.',
  'JabJob is not available for phone numbers from this country yet.': 'JabJob لسه مش متاح لأرقام البلد دي.',
  'This account is disabled.': 'الحساب ده موقوف.',
  'Please tell us your name.': 'اكتب اسمك.',
  'Please tell us your company name.': 'اكتب اسم الشركة.',
  'Please sign in again.': 'سجّل دخول تاني.',
  'Please accept the video consent first.': 'وافق على شروط الفيديو الأول.',
  'This job is closed or the link is wrong.': 'الوظيفة دي اتقفلت أو اللينك غلط.',
  'You already applied to this job.': 'إنت قدّمت على الوظيفة دي قبل كده.',
  'Please answer every question before sending.': 'جاوب على كل الأسئلة قبل ما تبعت.',
  'The time to answer has passed. The employer can give you more time.': 'وقت الإجابة خلص. صاحب الشغل يقدر يديك وقت زيادة.',
  'This application is not waiting for answers.': 'الطلب ده مش مستني إجابات.',
  'This application is already closed.': 'الطلب ده اتقفل.',
  'Video is too large.': 'الفيديو حجمه كبير.',
  'Upload the video first.': 'ارفع الفيديو الأول.',
  'Answers can be up to 90 seconds.': 'الإجابة أقصاها 90 ثانية.',
  'The recording is empty. Check your microphone and try again.': 'التسجيل فاضي. اتأكد من المايك وجرّب تاني.',
  'Record and publish a Vesume first.': 'سجّل Vesume وانشره الأول.',
  'Pick the role this Vesume is for.': 'اختار الوظيفة اللي الـ Vesume ده ليها.',
  'This slot was just taken. Please pick another one.': 'الميعاد ده اتحجز دلوقتي. اختار ميعاد تاني.',
  'This time has passed. Please pick another one.': 'الميعاد ده عدّى. اختار ميعاد تاني.',
};

export const serverMessage = (text: string, lang: string) => (lang === 'ar' && AR[text]) || text;
