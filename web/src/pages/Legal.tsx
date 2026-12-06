import { Link } from 'react-router-dom';

// Privacy policy and terms. Linked from the app stores' listings (required) and the Account page.
// Keep in step with what the code does: see README "AI scope", "Videos", "Messaging", "Plans".
const CONTACT = 'support@jabjobs.com';
const UPDATED = '6 December 2026';

export function Privacy() {
  return (
    <div className="page legal">
      <h2>Privacy policy</h2>
      <p className="muted small">Last updated {UPDATED}</p>
      <p>JabJob is a hiring app: people looking for work show their skills in short videos, and employers
        shortlist them. This page says what we collect, why, who we share it with and how to delete it.</p>

      <h3>What we collect</h3>
      <ul>
        <li><b>Phone number and name</b>, to create your account and sign you in with a one-time code.</li>
        <li><b>Candidates:</b> your videos (Vesumes and video answers), the scripts you type, the roles, skills,
          languages, area and availability you choose, and your applications.</li>
        <li><b>Employers:</b> your company name, the jobs you create (including the chat with the job assistant),
          your swipes, ratings and notes on candidates, and your plan and payments.</li>
        <li><b>Technical data:</b> your IP address (to limit sign-in code abuse) and error reports when the app
          crashes. We do not use advertising trackers.</li>
      </ul>

      <h3>How we use it</h3>
      <ul>
        <li>To show candidates' published Vesumes to employers who are hiring for matching roles, and video
          answers only to the employer who asked the questions.</li>
        <li>A candidate's phone number is shared with an employer only after the employer invites them to a
          round 2 interview.</li>
        <li>To send you sign-in codes and hiring updates by WhatsApp or SMS.</li>
        <li><b>AI:</b> we use AI only for communication: transcripts, captions, skill tag suggestions, spoken
          language and delivery hints, and drafting job cards. AI never judges faces, emotions, personality
          or appearance, and never rejects anyone. A person always decides.</li>
      </ul>

      <h3>Who we share it with</h3>
      <p>Only the services we need to run JabJob, each under its own privacy terms: our server and video storage
        provider; our WhatsApp / SMS provider (to send messages); Anthropic (the job assistant, when you use it);
        a speech-to-text provider (captions); Paymob (card and wallet payments, we never see full card
        numbers); and Sentry (error reports). We do not sell your data.</p>

      <h3>How long we keep it</h3>
      <p>As long as your account exists. You can delete any video at any time. When you delete your account,
        your videos are deleted from storage, your profile is removed, and your name and phone number are
        removed from applications. Backups are kept for up to 30 days, then overwritten. Payment records are
        kept as long as tax law requires.</p>

      <h3>Delete your account</h3>
      <p>In the app: <Link to="/account">Account</Link> → Delete account. Or write to{' '}
        <a href={`mailto:${CONTACT}`}>{CONTACT}</a> from your account's phone number on WhatsApp or by email and
        we will delete it within 30 days.</p>

      <h3>Your rights</h3>
      <p>You can see, correct, download or delete your data. Write to <a href={`mailto:${CONTACT}`}>{CONTACT}</a>.
        JabJob is not for people under 18.</p>
    </div>
  );
}

export function Terms() {
  return (
    <div className="page legal">
      <h2>Terms of use</h2>
      <p className="muted small">Last updated {UPDATED}</p>
      <ul>
        <li>Use your own phone number and real information. One account per person.</li>
        <li>Candidates: post only videos of yourself. Do not include other people's personal data, nudity,
          hate or anything illegal. We may remove videos that break these rules.</li>
        <li>Employers: post only real jobs that you are hiring for. Do not ask candidates for money. Do not use
          candidates' videos or contact details for anything other than hiring for your job. Do not choose or
          reject people because of religion, gender, age or appearance, except for casting and modelling roles
          that JabJob has approved.</li>
        <li>Zero tolerance: JabJob does not allow objectionable content or abusive users. Anyone can report a
          video, a job or a person (the Report link, or the ⋮ menu in a chat), and anyone can block a conversation.
          Our team reviews every report within 24 hours, removes content that breaks these terms and bans the
          account that posted it.</li>
        <li>AI hints help with communication only. Hiring decisions are yours.</li>
        <li>You can delete your account at any time in the app (Account, then Delete account). This removes
          your profile and videos.</li>
        <li>Paid plans renew only when you pay again. You can ask for a refund within 14 days if you have not
          used the plan. Prices are in Egyptian pounds unless shown otherwise.</li>
        <li>We may suspend accounts that break these terms. Questions: <a href={`mailto:${CONTACT}`}>{CONTACT}</a>.</li>
      </ul>
      <p><Link to="/privacy">Privacy policy</Link></p>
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
