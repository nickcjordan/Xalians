import species from '@xalians/content/species.json';
// import ProjectPage from './pages/projectPage';
// import FAQPage from './pages/faqPage';
// import DesignerPage from './pages/designerPage';
// import GeneratorPage from './pages/generatorPage';
// import UserAccountPage from './pages/userAccountPage';
// import UserDetailsPage from './pages/userDetailsPage';
// import CommunityPage from './pages/communityPage';
// import Sandbox from './pages/sandbox';
// import TestPage from './pages/testPage';
// import Sandboxtwo from './pages/sandboxtwo';
// import Sandboxthree from './pages/sandboxthree';
// import DuelPage from './pages/games/duelPage';
// import DuelStartPage from './pages/games/duelStartPage';


import XalianNavbar from './components/navbar';
import React, { Suspense, lazy } from 'react';
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
  useLocation,
  useParams,
} from "react-router";

import { Amplify } from 'aws-amplify';
import awsconfig from './aws-exports';

import { TooltipProvider } from '@/components/ui/tooltip';
import { Toaster } from '@/components/ui/sonner';
import { ErrorBoundary } from '@/components/system/status';
import { SiteFooter } from '@/components/system/site-footer';
import { pageview } from '@/lib/analytics';

Amplify.configure(awsconfig);

const Home = lazy(() => import('./pages/home'));
const PrivacyPage = lazy(() => import('./pages/privacyPage'));
// The former home page, kept unlinked as a reusable overview.
const OverviewPage = lazy(() => import('./pages/overviewPage'));
// The style guide imports every design-system primitive and exists only as a
// developer reference. Vite replaces import.meta.env.DEV at build time, so a
// production build drops both this import and the /styleguide route rather
// than emitting a large player-inaccessible chunk.
const includeStyleGuide = import.meta.env.DEV || import.meta.env.MODE === 'styleguide';
const StyleGuidePage = includeStyleGuide
  ? lazy(() => import('./pages/styleGuidePage'))
  : null;
// The Creature Studio review screen is a dev-only tool: its API lives inside the
// Vite dev server (studio/plugin.js, apply: 'serve'), so it has nothing to talk
// to in a production build. Gated exactly like the style guide: Vite replaces
// import.meta.env.DEV with false, and the import and routes are dropped.
const includeStudio = import.meta.env.DEV;
const StudioPage = includeStudio ? lazy(() => import('./pages/studioPage')) : null;
const GeneratorPage = lazy(() => import('./pages/generatorPage'));
const UserAccountPage = lazy(() => import('./pages/userAccountPage'));
const UserDetailsPage = lazy(() => import('./pages/userDetailsPage'));
const RecordPage = lazy(() => import('./pages/recordPage'));
const TradeBuilderPage = lazy(() => import('./pages/tradeBuilderPage'));
const TradePage = lazy(() => import('./pages/tradePage'));
const ArcadePage = lazy(() => import('./pages/arcadePage'));
const ArtilleryGamePage = lazy(() => import('./pages/games/artilleryGamePage'));
const SolitaireGamePage = lazy(() => import('./pages/games/solitaireGamePage'));
const HazardSweepGamePage = lazy(() => import('./pages/games/hazardSweepGamePage'));
const RelayMergeGamePage = lazy(() => import('./pages/games/relayMergeGamePage'));
const ArcadeMatchGamePage = lazy(() => import('./pages/games/arcadeMatchGamePage'));
const DuelStartPage = lazy(() => import('./pages/games/duelStartPage'));
const ReclamationPage = lazy(() => import('./pages/games/reclamationPage'));
const DuelPlaygroundPage = lazy(() => import('./pages/games/duelPlaygroundPage'));
const EncyclopediaPage = lazy(() => import('./pages/encyclopediaPage'));
const LongReturnPage = lazy(() => import('./pages/games/longReturnPage'));
const PowerworksPage = lazy(() => import('./pages/games/powerworksPage'));
const PowerworksTurnsPage = lazy(() => import('./pages/games/powerworksTurns/powerworksTurnsPage'));
const PowerworksBlendPage = lazy(() => import('./pages/games/powerworksBlend/powerworksBlendPage'));
const NotFoundPage = lazy(() => import('./pages/system/notFoundPage'));
const DevErrorPage = lazy(() => import('./pages/system/devErrorPage'));


// The legacy species detail route accepted either a zero-padded numeric id
// (e.g. "00001") or, per SpeciesDetailPage's own comment, a shorter numeric
// string it pads itself. The encyclopedia's species key is the lowercase
// species name instead, so this redirect resolves the incoming id against
// species.json and hands the result to the new route. An id that matches
// nothing lands on the Bestiary grid rather than a broken page.
function PreserveLocationRedirect({ to }) {
  const location = useLocation();
  return <Navigate replace to={{ pathname: to, search: location.search, hash: location.hash }} />;
}

function RedirectSpecies() {
  const { id = '' } = useParams();
  const location = useLocation();
  let inboundId = id.toString();
  if (inboundId && inboundId.length < 5 && /^\d+$/.test(inboundId)) {
    inboundId = inboundId.padStart(5, '0');
  }
  let xal = species.find((x) =>
    x.id === inboundId || x.name.toLowerCase() === id.toLowerCase()
  );
  const pathname = xal ? `/encyclopedia/species/${xal.name.toLowerCase()}` : '/encyclopedia/species';
  return <Navigate replace to={{ pathname, search: location.search, hash: location.hash }} />;
}

function UserDetailsRoute() {
  const { id } = useParams();
  return <UserDetailsPage id={id} />;
}

function RecordRoute() {
  const { id } = useParams();
  return <RecordPage id={id} />;
}

function TradeRoute() {
  const { id } = useParams();
  return <TradePage id={id} />;
}

// The footer reads as chrome (browse, configure, manage) so it stays off the
// immersive tier's play surfaces (docs/DESIGN_SYSTEM.md section 1): the duel
// board, a Reclamation match, Long Return, Powerworks, and an Arcade game in
// progress. The Arcade hub itself is an index page, not play, so it keeps
// the footer; only a specific game route (/arcade/<game>) hides it.
const IMMERSIVE_PREFIXES = ['/duel', '/reclamation', '/long-return', '/powerworks'];

function isImmersiveRoute(pathname) {
  // The dev-only Creature Studio is a fixed one-screen workspace with its own slim header.
  if (import.meta.env.DEV && (pathname === '/studio' || pathname.startsWith('/studio/'))) return true;
  if (IMMERSIVE_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(prefix + '/'))) {
    return true;
  }
  return /^\/arcade\/[^/]+/.test(pathname);
}

function SiteFooterGate() {
  const location = useLocation();
  if (isImmersiveRoute(location.pathname)) {
    return null;
  }
  return <SiteFooter />;
}

function RouteAnalytics() {
  const location = useLocation();
  const lastLocation = React.useRef(null);
  React.useEffect(() => {
    if (lastLocation.current === location) return;
    lastLocation.current = location;
    void pageview(location.pathname);
  }, [location]);
  return null;
}

export function AppRoutes() {
  return (
    // The footer is inside this Suspense boundary on purpose. It is a static
    // import while every page is lazy, so rendering it as a sibling of the
    // boundary painted the footer alone - against an otherwise empty page,
    // under a stray "Loading..." - for as long as the page chunk took to
    // arrive (measured at ~1.2s on a throttled connection). Suspending the
    // whole document instead means the page and its chrome land in one frame.
    //
    // The fallback is deliberately empty rather than a spinner or a skeleton:
    // the gap is short, and on a fast connection a flashed placeholder is more
    // jarring than a brief hold on the previous frame.
    <Suspense fallback={null}>
      <ErrorBoundary>
        <RouteAnalytics />
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/privacy" element={<PrivacyPage />} />
          <Route path="/overview" element={<OverviewPage />} />
          <Route path="/generator" element={<GeneratorPage />} />
          {/* legacy lore pages retired in favor of the Encyclopedia (docs/design/xalian-encyclopedia-page.md) */}
          <Route path="/species" element={<PreserveLocationRedirect to="/encyclopedia/species" />} />
          <Route path="/species/:id" element={<RedirectSpecies />} />
          <Route path="/user/:id" element={<UserDetailsRoute />} />
          <Route path="/xalian/:id" element={<RecordRoute />} />
          <Route path="/trade/new" element={<TradeBuilderPage />} />
          <Route path="/trade/:id" element={<TradeRoute />} />
          <Route path="/planets" element={<PreserveLocationRedirect to="/encyclopedia/worlds" />} />
          <Route path="/glossary" element={<PreserveLocationRedirect to="/encyclopedia/index" />} />
          <Route path="/encyclopedia/*" element={<EncyclopediaPage />} />
          {/* the design system reference - unlinked from the navbar, it is a
              developer tool rather than a page for players */}
          {StyleGuidePage && <Route path="/styleguide" element={<StyleGuidePage />} />}
          {StudioPage && <Route path="/studio" element={<StudioPage />} />}
          {StudioPage && <Route path="/studio/:creature" element={<StudioPage />} />}
          {StudioPage && <Route path="/studio/:creature/stage/:stage" element={<StudioPage />} />}
          {StudioPage && <Route path="/studio/:creature/:part" element={<StudioPage />} />}
          {/* throws on render, to exercise ErrorBoundary/ErrorPage - a developer
              route, unlinked like /styleguide */}
          <Route path="/dev/error" element={<DevErrorPage />} />
          {/* the duel's own affordance reference - also a developer tool,
              also deliberately unlinked */}
          <Route path="/duel/reference" element={<DuelPlaygroundPage />} />
          <Route path="/duel" element={<DuelStartPage />} />
          <Route path="/reclamation" element={<ReclamationPage />} />
          <Route path="/long-return" element={<LongReturnPage />} />
          <Route path="/powerworks" element={<PowerworksTurnsPage />} />
          <Route path="/powerworks/classic" element={<PowerworksPage />} />
          <Route path="/powerworks/blend" element={<PowerworksBlendPage />} />
          <Route path="/account" element={<UserAccountPage />} />
          <Route path="/arcade" element={<ArcadePage />} />
          <Route path="/arcade/artillery" element={<ArtilleryGamePage />} />
          <Route path="/arcade/patience" element={<SolitaireGamePage />} />
          <Route path="/arcade/sweep" element={<HazardSweepGamePage />} />
          <Route path="/arcade/relay" element={<RelayMergeGamePage />} />
          <Route path="/arcade/match" element={<ArcadeMatchGamePage />} />
          <Route path="/train" element={<PreserveLocationRedirect to="/arcade" />} />
          <Route path="/train/match" element={<PreserveLocationRedirect to="/arcade/match" />} />
          <Route path="/train/physics" element={<PreserveLocationRedirect to="/arcade/artillery" />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
        <SiteFooterGate />
      </ErrorBoundary>
    </Suspense>
  );
}

class App extends React.Component {

  render() {
    return (
      <TooltipProvider>
        <Router>
          <AppRoutes />
        </Router>
        <Toaster />
      </TooltipProvider>
    );
  }
  
}

export default App;
