import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { type ReactNode } from 'react';
import { useAuth } from './auth';
import Layout from './components/Layout';
import Landing from './pages/Landing';
import Login from './pages/Login';
import OtherSide from './pages/OtherSide';
import JobInterview from './pages/candidate/JobInterview';
import FindJobs from './pages/FindJobs';
import JobLink from './pages/JobLink';
import SkillCard from './pages/SkillCard';
import CandidateHome from './pages/candidate/Home';
import Profile from './pages/candidate/Profile';
import VesumeNew from './pages/candidate/VesumeNew';
import Applications from './pages/candidate/Applications';
import Boost from './pages/candidate/Boost';
import Invite from './pages/Invite';
import EmployerDashboard from './pages/employer/Dashboard';
import Pipeline from './pages/employer/Pipeline';
import CompanyEdit from './pages/employer/Company';
import Talent from './pages/employer/Talent';
import Team from './pages/employer/Team';
import CompanyPage from './pages/public/CompanyPage';
import ReplyQuestions from './pages/candidate/ReplyQuestions';
import EmployerJobs from './pages/employer/Jobs';
import JobSlides from './pages/employer/JobSlides';
import JobOverview from './pages/employer/JobOverview';
import Deck from './pages/employer/Deck';
import Shortlist from './pages/employer/Shortlist';
import EmployerPlan from './pages/employer/Plan';
import Account from './pages/Account';
import PrivacyData from './pages/PrivacyData';
import { ConsentGate } from './components/Consent';
import { Privacy, Support, Terms } from './pages/Legal';
import Inbox from './pages/Inbox';
import Chats from './pages/chat/Chats';
import Conversation from './pages/chat/Conversation';
import Calendar from './pages/employer/Calendar';
import Vesumes from './pages/candidate/Vesumes';
import ApplicationDetail from './pages/candidate/ApplicationDetail';
import Alerts from './pages/candidate/Alerts';
import ClipNew from './pages/candidate/ClipNew';
import RecordHub from './pages/candidate/RecordHub';
import Interested from './pages/candidate/Interested';
import { PageSkeleton } from './components/ui';
import InterviewRoom from './pages/employer/InterviewRoom';
import InterviewJoin from './pages/public/InterviewJoin';
import StopInvites from './pages/public/StopInvites';
import InterviewReport from './pages/public/InterviewReport';

function Guard({ role, children }: { role: 'candidate' | 'employer'; children: ReactNode }) {
  const { me, loading, unknown } = useAuth();
  const loc = useLocation();
  if (loading || (unknown && !me)) return <PageSkeleton />;
  if (!me) return <Navigate to={`/login?as=${role}&next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />;
  if (me.role !== role) return <OtherSide need={role} />;
  return <>{children}</>;
}

function Signed({ children }: { children: ReactNode }) {
  const { me, loading, unknown } = useAuth();
  const loc = useLocation();
  if (loading || (unknown && !me)) return <PageSkeleton />;
  if (!me) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname + loc.search + loc.hash)}`} replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <Layout>
      <ConsentGate>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/jobs" element={<FindJobs />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/terms" element={<Terms />} />
        <Route path="/support" element={<Support />} />
        <Route path="/account" element={<Signed><Account /></Signed>} />
        <Route path="/account/privacy" element={<Signed><PrivacyData /></Signed>} />
        <Route path="/inbox" element={<Signed><Inbox /></Signed>} />
        <Route path="/invite" element={<Signed><Invite /></Signed>} />
        <Route path="/messages" element={<Signed><Chats /></Signed>} />
        <Route path="/messages/:id" element={<Signed><Conversation /></Signed>} />
        <Route path="/j/:token" element={<JobLink />} />
        <Route path="/j/:token/interview" element={<Guard role="candidate"><JobInterview /></Guard>} />
        <Route path="/card/:slug" element={<SkillCard />} />
        <Route path="/c/:slug" element={<CompanyPage />} />
        <Route path="/i/:token" element={<InterviewJoin />} />
        <Route path="/stop/:token" element={<StopInvites />} />
        <Route path="/r/interview/:token" element={<InterviewReport />} />

        <Route path="/me" element={<Guard role="candidate"><CandidateHome /></Guard>} />
        <Route path="/me/profile" element={<Guard role="candidate"><Profile /></Guard>} />
        <Route path="/me/vesume/new" element={<Guard role="candidate"><VesumeNew /></Guard>} />
        <Route path="/me/applications" element={<Guard role="candidate"><Applications /></Guard>} />
        <Route path="/me/vesumes" element={<Guard role="candidate"><Vesumes /></Guard>} />
        <Route path="/me/alerts" element={<Guard role="candidate"><Alerts /></Guard>} />
        <Route path="/me/record" element={<Guard role="candidate"><RecordHub /></Guard>} />
        <Route path="/me/clip" element={<Guard role="candidate"><ClipNew /></Guard>} />
        <Route path="/me/interested" element={<Guard role="candidate"><Interested /></Guard>} />
        <Route path="/me/viewers" element={<Navigate to="/me/interested?tab=viewed" replace />} />
        <Route path="/me/boost" element={<Guard role="candidate"><Boost /></Guard>} />
        <Route path="/me/applications/:id" element={<Guard role="candidate"><ApplicationDetail /></Guard>} />
        <Route path="/me/applications/:id/answer" element={<Guard role="candidate"><ReplyQuestions /></Guard>} />

        <Route path="/employer" element={<Guard role="employer"><EmployerDashboard /></Guard>} />
        <Route path="/employer/jobs/:id/pipeline" element={<Guard role="employer"><Pipeline /></Guard>} />
        <Route path="/employer/company" element={<Guard role="employer"><CompanyEdit /></Guard>} />
        <Route path="/employer/team" element={<Guard role="employer"><Team /></Guard>} />
        <Route path="/employer/talent" element={<Guard role="employer"><Talent /></Guard>} />
        <Route path="/employer/jobs/new" element={<Guard role="employer"><JobSlides /></Guard>} />
        <Route path="/employer/jobs/:id/chat" element={<Guard role="employer"><JobSlides /></Guard>} />
        <Route path="/employer/jobs/:id" element={<Guard role="employer"><JobOverview /></Guard>} />
        <Route path="/employer/jobs/:id/deck" element={<Guard role="employer"><Deck /></Guard>} />
        <Route path="/employer/jobs" element={<Guard role="employer"><EmployerJobs /></Guard>} />
        <Route path="/employer/interviews/:id" element={<Guard role="employer"><InterviewRoom /></Guard>} />
        <Route path="/employer/calendar" element={<Guard role="employer"><Calendar /></Guard>} />
        <Route path="/employer/plan" element={<Guard role="employer"><EmployerPlan /></Guard>} />
        <Route path="/employer/jobs/:id/shortlist" element={<Guard role="employer"><Shortlist /></Guard>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </ConsentGate>
    </Layout>
  );
}
