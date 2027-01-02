import React, { Suspense, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import "@/App.css";

import { AuthProvider, useAuth } from "./contexts/AuthContext";
import api from "./api/client";
import { startAutoFlush } from "./offline/queue";
import { LangProvider, useLang } from "./contexts/LangContext";
import ErrorBoundary from "./components/ErrorBoundary";
import ScrollToTop from "./components/ScrollToTop";
import { CookieConsentProvider, useCookieConsent } from "./contexts/CookieConsentContext";

import Header from "./components/Header";
import MobileNav from "./components/MobileNav";
import AppSidebar from "./components/shell/AppSidebar";
import TopBar from "./components/shell/TopBar";
import "./components/shell/shell.css";
import useIsDesktop from "./hooks/useIsDesktop";
import Footer from "./components/Footer";
import InstallPrompt from "./components/InstallPrompt";
import UpdatePrompt from "./components/UpdatePrompt";
import AuthPage from "./pages/AuthPage";
import ProHomePage from "./pages/pro/ProHomePage";
import { PlanProvider } from "./contexts/PlanContext";
import TrialBanner from "./components/plan/TrialBanner";
import PaywallDialog from "./components/plan/PaywallDialog";
import SessionEnded from "./components/SessionEnded";
import EmailVerifyBanner from "./components/EmailVerifyBanner";

import { nextFrom } from "./utils/authNext";
import { afterSignIn, areaOf, homeFor, isOwnWork, isStaff, mayOpen } from "./utils/staff";
import { createLazyPages } from "./utils/lazyPage";
import { Toaster } from "sonner";

/* Route-level code splitting (utils/lazyPage.js). Only the two first
   screens are in the main bundle: the sign-in form and the pro's Heute.
   Everything else loads when its route is opened. A failed chunk after a
   deploy reloads the page once; see the module for the guard.

   Pages without `preload: false` are also fetched in the background once a
   pro is signed in: the job screen and its offline diary must still open in
   a cellar after the dashboard loaded, and the footer's legal pages too. The
   owner's screens and the public pages reached by a link (customer status,
   sub-contractor, accountant, password reset) are not preloaded: a pro
   never needs them. */
const { lazyPage, preloadAll } = createLazyPages(React.lazy);
const ProspectorPage = lazyPage(() => import("./pages/prospector/ProspectorPage"), { preload: false });
const AdminPage = lazyPage(() => import("./pages/admin/AdminPage"), { preload: false });
const TaxToolkitPage = lazyPage(() => import("./pages/pro/TaxToolkitPage"));
const EstimatePage = lazyPage(() => import("./pages/pro/EstimatePage"));
const PMProjectsPage = lazyPage(() => import("./pages/pro/PMProjectsPage"));
const PMProjectDetailPage = lazyPage(() => import("./pages/pro/PMProjectDetailPage"));
const ProInvoiceEditorPage = lazyPage(() => import("./pages/pro/ProInvoiceEditorPage"));
const QuoteEditorPage = lazyPage(() => import("./pages/pro/QuoteEditorPage"));
const MyInvoicesPage = lazyPage(() => import("./pages/pro/MyInvoicesPage"));
const RecurringPage = lazyPage(() => import("./pages/pro/RecurringPage"));
const MySchedulePage = lazyPage(() => import("./pages/pro/MySchedulePage"));
const ProSettingsPage = lazyPage(() => import("./pages/pro/ProSettingsPage"));
const AnfragenRechnerPage = lazyPage(() => import("./pages/pro/AnfragenRechnerPage"));
const CatalogsPage = lazyPage(() => import("./pages/pro/kataloge/CatalogsPage"));
const CustomerDetailPage = lazyPage(() => import("./pages/pro/CustomerDetailPage"));
const AuftraegePage = lazyPage(() => import("./pages/pro/AuftraegePage"));
const AnfragenPage = lazyPage(() => import("./pages/pro/anfragen/AnfragenPage"));
const OwnerCatalogPage = lazyPage(() => import("./pages/owner/OwnerCatalogPage"), { preload: false });
const KampagnenPage = lazyPage(() => import("./pages/owner/kampagnen/KampagnenPage"), { preload: false });
const KampagneAktePage = lazyPage(() => import("./pages/owner/kampagnen/KampagneAktePage"), { preload: false });
const VorlagenPage = lazyPage(() => import("./pages/owner/kampagnen/VorlagenPage"), { preload: false });
const WebsitesPage = lazyPage(() => import("./pages/owner/websites/WebsitesPage"), { preload: false });
const WebsiteAktePage = lazyPage(() => import("./pages/owner/websites/WebsiteAktePage"), { preload: false });
const CampaignOpenPage = lazyPage(() => import("./pages/campaign/CampaignOpenPage"), { preload: false });
// Pro pages that were in the main bundle until W3.
const OnboardingPage = lazyPage(() => import("./pages/OnboardingPage"));
const ProDashboard = lazyPage(() => import("./pages/pro/ProDashboardPage"));
const ToolsPage = lazyPage(() => import("./pages/pro/ToolsPage"));
const PlanPage = lazyPage(() => import("./pages/pro/PlanPage"));
const OverduePage = lazyPage(() => import("./pages/pro/OverduePage"));
const CustomersPage = lazyPage(() => import("./pages/pro/CustomersPage"));
const QuotesPage = lazyPage(() => import("./pages/pro/QuotesPage"));
const LeadCapturePage = lazyPage(() => import("./pages/pro/LeadCapturePage"));
const InvoiceFromProjectRedirect = lazyPage(() => import("./pages/pro/InvoiceFromProjectRedirect"));
const FeedbackPage = lazyPage(() => import("./pages/FeedbackPage"));
const NotFoundPage = lazyPage(() => import("./pages/NotFoundPage"));
// Legal pages: linked from every footer.
const PrivacyPolicyPage = lazyPage(() => import("./pages/legal/PrivacyPolicyPage"));
const TermsPage = lazyPage(() => import("./pages/legal/TermsPage"));
const ImprintPage = lazyPage(() => import("./pages/legal/ImprintPage"));
const DataRightsPage = lazyPage(() => import("./pages/legal/DataRightsPage"));
const RemovalPage = lazyPage(() => import("./pages/legal/RemovalPage"));
const DpaPage = lazyPage(() => import("./pages/legal/DpaPage"));
// Public pages a customer, sub-contractor or accountant opens from a link.
const PMPublicStatusPage = lazyPage(() => import("./pages/PMPublicStatusPage"), { preload: false });
const SubContractorPage = lazyPage(() => import("./pages/SubContractorPage"), { preload: false });
const AccountantSharePage = lazyPage(() => import("./pages/AccountantSharePage"), { preload: false });
const ForgotPasswordPage = lazyPage(() => import("./pages/ForgotPasswordPage"), { preload: false });
const VerifyEmailPage = lazyPage(() => import("./pages/VerifyEmailPage"), { preload: false });
const OptinConfirmPage = lazyPage(() => import("./pages/campaign/OptinConfirmPage"), { preload: false });

// Employees (migration 113): the invitation link, the own work, the own account.
const StaffInvitePage = lazyPage(() => import("./pages/staff/StaffInvitePage"), { preload: false });
const MeineArbeitPage = lazyPage(() => import("./pages/staff/MeineArbeitPage"), { preload: false });
const MeinAuftragPage = lazyPage(() => import("./pages/staff/MeinAuftragPage"), { preload: false });
const MeineZeitenPage = lazyPage(() => import("./pages/staff/MeineZeitenPage"), { preload: false });
const MeinKontoPage = lazyPage(() => import("./pages/staff/MeinKontoPage"), { preload: false });
const MyWorkShell = lazyPage(() => import("./components/staff/MyWorkShell"), { preload: false });
const NotYoursPage = lazyPage(() => import("./pages/staff/NotYoursPage"), { preload: false });

/* Which accounts open a page (utils/staff.js mayOpen). A page without roles
   is closed to employees; utils/staff.test.mjs lists what they reach. The
   server decides on its own for every request (services/staff_access.py). */
const OFFICE = ["tradesperson", "office"];
const STAFF = ["office", "worker"];
const EVERYONE = ["tradesperson", "admin", "office", "worker"];

const Loader = () => (
  <div className="min-h-screen bg-cream flex items-center justify-center" data-testid="app-loader">
    <div className="w-10 h-10 border-2 border-teal/30 border-t-teal rounded-full animate-spin" />
  </div>
);

/* While a page's chunk loads. Inside the app shell only the content area
   waits, so this is a block rather than a full screen, and the spinner
   appears after a short delay: a chunk already in the browser cache arrives
   before it and nothing flashes. */
function PageLoader() {
  const [show, setShow] = React.useState(false);
  React.useEffect(() => {
    const id = setTimeout(() => setShow(true), 200);
    return () => clearTimeout(id);
  }, []);
  return (
    <div className="min-h-[50vh] flex items-center justify-center" data-testid="page-loader" aria-busy="true">
      {show && <div className="w-8 h-8 border-2 border-teal/30 border-t-teal rounded-full animate-spin" />}
    </div>
  );
}

function ProtectedRoute({ children, roles }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Loader />;
  if (!user) return <Navigate to="/auth" replace state={{ from: location }} />;
  if (!user.onboarding_complete) return <Navigate to="/onboarding" replace />;
  /* `is_admin`: the owner runs the admin panel from their tradesperson login
     (ADMIN_EMAILS on the server). An employee is told whose page it is: a
     colleague may have sent the link. */
  if (!mayOpen(user, roles)) return isStaff(user) ? <NotYoursPage /> : <Navigate to="/" replace />;
  return children;
}

function RoleHome() {
  const { user } = useAuth();
  if (user.role === "admin") return <Navigate to="/admin" replace />;
  if (homeFor(user) !== "/") return <Navigate to={homeFor(user)} replace />;
  return <ProHomePage />;
}

function AuthRoute() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Loader />;
  if (user) {
    if (!user.onboarding_complete) return <Navigate to="/onboarding" replace />;
    /* Back to the page that sent the visitor here (utils/authNext.js). */
    return <Navigate to={afterSignIn(user, nextFrom(location.state, location.search))} replace />;
  }
  return <AuthPage />;
}

function OnboardingRoute() {
  const { user, loading } = useAuth();
  if (loading) return <Loader />;
  if (!user) return <Navigate to="/auth" replace />;
  if (user.onboarding_complete) return <Navigate to="/" replace />;
  return <OnboardingPage />;
}

function AppShell() {
  const { user, loading } = useAuth();
  const { t } = useLang();
  /* Not for a worker: none of these pages is theirs. */
  const preload = !!user && areaOf(user) !== "worker";
  React.useEffect(() => {
    if (!preload) return undefined;
    const id = setTimeout(preloadAll, 3000);
    return () => clearTimeout(id);
  }, [preload]);
  const location = useLocation();
  /* From 1024 px a signed-in page gets the left sidebar and the top bar
     instead of the Header; below that Header and MobileNav are unchanged.
     Decided here rather than with CSS so only one of the two (and one
     notification bell) is ever mounted. */
  const desktop = useIsDesktop();

  const hideChrome =
    location.pathname === "/auth" ||
    location.pathname === "/onboarding" ||
    /* The Prospector sits in the sidebar shell on a desk; a phone keeps
       its own header and bottom bar. */
    (location.pathname.startsWith("/prospector") && !desktop) ||
    location.pathname.startsWith("/p/") ||
    location.pathname.startsWith("/v/") ||
    location.pathname.startsWith("/einwilligung/") ||
    location.pathname.startsWith("/sub/") ||
    location.pathname.startsWith("/accountant/") ||
    location.pathname.startsWith("/folie/") ||
    location.pathname === "/forgot-password" ||
    location.pathname === "/reset-password" ||
    location.pathname === "/verify" ||
    location.pathname === "/einladung" ||
    location.pathname === "/privacy" ||
    location.pathname === "/terms" ||
    location.pathname === "/imprint" ||
    location.pathname === "/data-rights" ||
    location.pathname === "/remove" ||
    location.pathname === "/avv";
  const showChrome = !!user && !hideChrome;
  const withSidebar = showChrome && desktop;
  /* The own work of an employee has its clock and tabs at the bottom. */
  const ownWork = showChrome && !desktop && isOwnWork(location.pathname);
  /* Replay what was captured offline as soon as the connection returns —
     only for the signed-in pro whose entries they are, and only on app
     pages. It ran for every visitor, and a 401 on a public page (imprint,
     customer link) deleted the entries and sent the visitor to /auth. */
  const flushUserId = showChrome && !loading ? user.id : null;
  React.useEffect(() => startAutoFlush(api, flushUserId), [flushUserId]);

  if (loading) return <Loader />;
  /* The legal links on every page a person can land on: sign-in, the app,
     the customer portal and the payment page (§ 5 ECG wants the imprint
     "leicht und unmittelbar erreichbar"). It was rendered only inside the
     legal pages themselves, which have their own and are skipped here, as
     are the admin, prospector and presentation screens. */
  const legalPaths = ["/privacy", "/terms", "/imprint", "/data-rights", "/remove", "/avv"];
  const showFooter =
    !legalPaths.includes(location.pathname) &&
    !location.pathname.startsWith("/admin") &&
    !location.pathname.startsWith("/prospector") &&
    !location.pathname.startsWith("/folie/");

  return (
    <div className="App min-h-screen bg-cream">
      <ScrollToTop />
      {showChrome && !withSidebar && <Header />}
      <div className={withSidebar ? "sms-app" : undefined}>
      {withSidebar && <AppSidebar />}
      <div className={withSidebar ? "sms-main" : undefined}>
      {withSidebar && <TopBar />}
      {/* The trial's days left, or the read-only line after it (P5). */}
      {showChrome && user.role === "tradesperson" && (
        <>
          <TrialBanner hidden={location.pathname === "/billing"} />
          {/* Until the address is confirmed (migration 100). */}
          <EmailVerifyBanner />
        </>
      )}
      <div className={withSidebar ? "sms-content" : undefined}>

      {/* One boundary around the whole route tree. React unmounts the entire
          app on an uncaught render error, so a single bad field reference —
          `monthly_fees` coming back as a list and being handed to toFixed —
          left a tradesperson looking at a blank browser window with no way
          back but the back button.

          `resetKey`, not `key`. As a key this remounted every screen in the
          app on every navigation, parameter changes included, which is what
          made switching trade on the calculation page tear the page down and
          rebuild it. The boundary clears itself on the path changing instead;
          see the note in ErrorBoundary.jsx. */}
      <ErrorBoundary t={t} resetKey={location.pathname}>
      <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/auth" element={<AuthRoute />} />
        {/* Public by necessity: the person using these is locked out. Both
            the request form and the redemption form live on one component —
            the mail lands back on /reset-password?token=…. */}
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ForgotPasswordPage />} />
        <Route path="/verify" element={<VerifyEmailPage />} />
        <Route path="/onboarding" element={<OnboardingRoute />} />
        {/* An invited employee sets a password here (/einladung?token=…). */}
        <Route path="/einladung" element={<StaffInvitePage />} />

        {/* Legal & privacy pages — public, reachable by anyone */}
        <Route path="/privacy" element={<PrivacyPolicyPage />} />
        <Route path="/terms" element={<TermsPage />} />
        <Route path="/imprint" element={<ImprintPage />} />
        <Route path="/data-rights" element={<DataRightsPage />} />
        <Route path="/remove" element={<RemovalPage />} />
        <Route path="/avv" element={<DpaPage />} />
        {/* The German names people type and other sites link to. */}
        <Route path="/impressum" element={<Navigate to="/imprint" replace />} />
        <Route path="/agb" element={<Navigate to="/terms" replace />} />
        <Route path="/datenschutz" element={<Navigate to="/privacy" replace />} />
        <Route path="/dpa" element={<Navigate to="/avv" replace />} />

        {/* PM public customer status page — no auth required */}
        <Route path="/p/:shareToken" element={<PMPublicStatusPage />} />
        {/* PM sub-contractor scoped page — no auth required */}
        <Route path="/sub/:subToken" element={<SubContractorPage />} />
        {/* Accountant share view — no auth required */}
        <Route path="/accountant/:token" element={<AccountantSharePage />} />
        {/* Folierungsrechner für Endkunden: ohne Login, ohne Chrome. */}
        <Route
          path="/feedback"
          element={
            <ProtectedRoute>
              <FeedbackPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/"
          element={
            <ProtectedRoute roles={EVERYONE}>
              <RoleHome />
            </ProtectedRoute>
          }
        />

        {/* Employees: the own work and the own account. Office staff has both
            beside the office pages. */}
        <Route element={<ProtectedRoute roles={STAFF}><MyWorkShell /></ProtectedRoute>}>
          <Route path="/meine-arbeit" element={<MeineArbeitPage />} />
          <Route path="/meine-arbeit/zeiten" element={<MeineZeitenPage />} />
          <Route path="/meine-arbeit/:jobId" element={<MeinAuftragPage />} />
          <Route path="/mein-konto" element={<MeinKontoPage />} />
        </Route>

        {/* The business; OFFICE pages also for office staff */}
        <Route
          path="/billing"
          element={
            <ProtectedRoute roles={["tradesperson"]}>
              <PlanPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/tools"
          element={
            <ProtectedRoute roles={["tradesperson"]}>
              <ToolsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customers"
          element={
            <ProtectedRoute roles={OFFICE}>
              <CustomersPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customers/:customerId"
          element={
            <ProtectedRoute roles={OFFICE}>
              <CustomerDetailPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/leads/new"
          element={
            <ProtectedRoute roles={OFFICE}>
              <LeadCapturePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/recurring"
          element={
            <ProtectedRoute roles={OFFICE}>
              <RecurringPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/estimate"
          element={
            <ProtectedRoute roles={OFFICE}>
              <EstimatePage />
            </ProtectedRoute>
          }
        />
        {/* One component, two states, distinguished by the URL: /estimate is
            the trade cards and /estimate/maler is that trade's templates. A
            real route rather than component state, so back works, the page can
            be shared, and a reload does not drop the pro at the start. */}
        <Route
          path="/estimate/:trade"
          element={
            <ProtectedRoute roles={OFFICE}>
              <EstimatePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/quotes"
          element={
            <ProtectedRoute roles={OFFICE}>
              <QuotesPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/quotes/:quoteId"
          element={
            <ProtectedRoute roles={OFFICE}>
              <QuoteEditorPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/my-invoices"
          element={
            <ProtectedRoute roles={OFFICE}>
              <MyInvoicesPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/overdue"
          element={
            <ProtectedRoute roles={OFFICE}>
              <OverduePage />
            </ProtectedRoute>
          }
        />
        {/* /pro-calendar is gone. It was superseded by /schedule and had been
            dead for some time: its loader did Promise.all over /api/bookings,
            a router that does not exist, so the whole thing rejected into an
            empty catch and the page never learned its own pro id. All 84
            availability cells were inert — clicking one produced no request
            and no change — and a failed load rendered as the cheerful line
            "Your schedule is beautifully clear". Redirected rather than
            dropped, so an old bookmark still lands somewhere useful. */}
        <Route path="/pro-calendar" element={<Navigate to="/schedule" replace />} />
        <Route
          path="/jobs/:jobId/invoice"
          element={
            <ProtectedRoute roles={OFFICE}>
              <ProInvoiceEditorPage />
            </ProtectedRoute>
          }
        />
        {/* The same editor for a draft with no job behind it — an external
            invoice typed in on "Meine Rechnungen". It had no screen at all,
            so it could not be given a Leistungsdatum and never be issued. */}
        <Route
          path="/invoices/:invoiceId/edit"
          element={
            <ProtectedRoute roles={OFFICE}>
              <ProInvoiceEditorPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/tax"
          element={
            <ProtectedRoute roles={["tradesperson"]}>
              <TaxToolkitPage />
            </ProtectedRoute>
          }
        />
        {/* Anfragen: the inbox of every lead. pages/pro/anfragen/. */}
        <Route path="/anfragen" element={<ProtectedRoute roles={OFFICE}><AnfragenPage /></ProtectedRoute>} />
        <Route path="/anfragen/:id" element={<ProtectedRoute roles={OFFICE}><AnfragenPage /></ProtectedRoute>} />
        {/* Aufträge: the plain jobs. pages/pro/AuftraegePage.jsx. */}
        <Route
          path="/auftraege"
          element={
            <ProtectedRoute roles={OFFICE}>
              <AuftraegePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/projects"
          element={
            <ProtectedRoute roles={OFFICE}>
              <PMProjectsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/schedule"
          element={
            <ProtectedRoute roles={OFFICE}>
              <MySchedulePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/projects/:id"
          element={
            <ProtectedRoute roles={OFFICE}>
              <PMProjectDetailPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/invoice-from-project/:id"
          element={
            <ProtectedRoute roles={OFFICE}>
              <InvoiceFromProjectRedirect />
            </ProtectedRoute>
          }
        />

        {/* Shared */}
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <ProDashboard />
            </ProtectedRoute>
          }
        />
        {/* Folierung lebt jetzt als Gewerk auf der Kalkulationsseite. */}
        <Route path="/folierung" element={<Navigate to="/estimate/folierung" replace />} />
        {/* Die Preise werden jetzt in der Karte „Meine Preise“ bearbeitet. */}
        <Route path="/folierung/preise" element={<Navigate to="/estimate/folierung?preise=1" replace />} />
        <Route
          path="/settings"
          element={
            <ProtectedRoute>
              <ProSettingsPage />
            </ProtectedRoute>
          }
        />
        {/* Anfragen-Rechner: the business's website calculator (pro only). */}
        <Route
          path="/settings/anfragen-rechner"
          element={
            <ProtectedRoute roles={["tradesperson"]}>
              <AnfragenRechnerPage />
            </ProtectedRoute>
          }
        />
        {/* Artikelkataloge of wholesalers (DATANORM, CSV). */}
        <Route
          path="/settings/artikelkataloge"
          element={
            <ProtectedRoute roles={["tradesperson"]}>
              <CatalogsPage />
            </ProtectedRoute>
          }
        />
        {/* Prospector: the owner's sales workbench. Admin only, like /admin. */}
        <Route
          path="/prospector"
          element={
            <ProtectedRoute roles={["admin"]}>
              <ProspectorPage />
            </ProtectedRoute>
          }
        />
        {/* Mein Katalog: what the platform sells to businesses. Owner only, like /admin. */}
        <Route
          path="/owner/katalog"
          element={
            <ProtectedRoute roles={["admin"]}>
              <OwnerCatalogPage />
            </ProtectedRoute>
          }
        />
        {/* Kampagnen: letters, postcards and calls to Prospector businesses. Owner only. */}
        <Route path="/owner/kampagnen" element={<ProtectedRoute roles={["admin"]}><KampagnenPage /></ProtectedRoute>} />
        <Route path="/owner/kampagnen/vorlagen" element={<ProtectedRoute roles={["admin"]}><VorlagenPage /></ProtectedRoute>} />
        <Route path="/owner/kampagnen/:id" element={<ProtectedRoute roles={["admin"]}><KampagneAktePage /></ProtectedRoute>} />
        {/* Websites: customer sites registry and minutes log. Owner only. */}
        <Route path="/owner/websites" element={<ProtectedRoute roles={["admin"]}><WebsitesPage /></ProtectedRoute>} />
        <Route path="/owner/websites/:id" element={<ProtectedRoute roles={["admin"]}><WebsiteAktePage /></ProtectedRoute>} />
        {/* The page a campaign letter opens: preview, call-back form, objection. Public. */}
        <Route path="/v/:code" element={<CampaignOpenPage />} />
        <Route path="/v/:code/stop" element={<CampaignOpenPage stop />} />
        <Route path="/einwilligung/:token" element={<OptinConfirmPage />} />
        {/* Admin */}
        <Route
          path="/admin"
          element={
            <ProtectedRoute roles={["admin"]}>
              <AdminPage />
            </ProtectedRoute>
          }
        />

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
      </Suspense>
      </ErrorBoundary>
      </div>

      {showFooter && <Footer className={ownWork ? "pb-48" : showChrome ? "pb-24 md:pb-6" : ""} />}
      </div>
      </div>

      {showChrome && <MobileNav />}

      {showChrome && <BottomPrompts raised={ownWork} />}
    </div>
  );
}

/**
 * The bottom-left stack: install nudge, then update banner.
 *
 * Three separate components were each positioning themselves `fixed bottom-20`
 * — the cookie banner, the install prompt and the update banner — so whenever
 * two of them had something to say they were drawn on the same strip of screen.
 * The update banner is the one with the highest z-index, which meant it landed
 * on top of the cookie banner and covered the accept buttons of a legal gate.
 *
 * These two now share one column so they stack instead of overlapping, and the
 * column yields entirely while the cookie banner is up: consent is a gate, it
 * is answered once, and nothing may sit over it. `pointer-events-none` on the
 * column keeps the gap between the cards from swallowing taps meant for the
 * page underneath; each card turns them back on for itself.
 */
function BottomPrompts({ raised }) {
  const { bannerVisible } = useCookieConsent();
  if (bannerVisible) return null;
  return (
    <div className={`fixed ${raised ? "bottom-[10.5rem]" : "bottom-20"} left-3 right-3 md:left-auto md:right-6 md:max-w-sm
                    z-[300] flex flex-col gap-2 pointer-events-none`}>
      <InstallPrompt />
      <UpdatePrompt />
    </div>
  );
}

/**
 * Applies the language the account was created in.
 *
 * It has to live here rather than inside `LangProvider`, because the language
 * provider wraps the auth one — the interface needs words before it knows who
 * is looking at it. So the account's answer arrives later, and this carries it
 * across. It renders nothing.
 */
function AccountLanguage() {
  const { user } = useAuth();
  const { lang, adoptAccountLang } = useLang();
  useEffect(() => {
    if (user?.lang) adoptAccountLang(user.lang);
  }, [user?.lang, adoptAccountLang]);
  /* An employee has no settings page to save the language on, so choosing
     one in the menu saves it to the account. Only a change made while signed
     in; what the device had before stays the device's. */
  const staffId = isStaff(user) ? user.id : null;
  const accountLang = user?.lang;
  const last = React.useRef(null);
  useEffect(() => {
    const before = last.current;
    last.current = staffId ? { staffId, lang } : null;
    if (!staffId || !before || before.staffId !== staffId || before.lang === lang || lang === accountLang) return;
    api.patch("/api/auth/language", { lang }).catch(() => {});
  }, [staffId, lang, accountLang]);
  return null;
}

/* On a phone above the bottom bar (and the keyboard): at the top a message
   lay on the bell and the account button, and far from the thumb. A page with
   a bar of its own above the bottom bar says its height in --dock-h. */
const TOAST_BOTTOM = "calc(min(max(var(--tabbar-h, 0px) + var(--dock-h, 0px), var(--kb, 0px)), 100vh - 160px) + 12px)";
function Messages() {
  const desktop = useIsDesktop();
  return (
    <Toaster position={desktop ? "top-right" : "bottom-center"} richColors closeButton
             offset={desktop ? undefined : { bottom: TOAST_BOTTOM }}
             mobileOffset={{ bottom: TOAST_BOTTOM, left: 12, right: 12 }} />
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <LangProvider>
        <AuthProvider>
          <AccountLanguage />
          <CookieConsentProvider>
            <PlanProvider>
              <AppShell />
              {/* A 402 from the plan gate opens this (api/client.js). */}
              <PaywallDialog />
              <SessionEnded />
            </PlanProvider>
            <Messages />
          </CookieConsentProvider>
        </AuthProvider>
      </LangProvider>
    </BrowserRouter>
  );
}
