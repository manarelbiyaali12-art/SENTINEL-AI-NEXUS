import { MotionConfig } from "motion/react";
import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { ErrorBoundary, Skeleton } from "./components/ui";
import { RequireAuth } from "./auth/AuthContext";
import AppLayout from "./layouts/AppLayout";

// Chargement différé : chaque page n'est téléchargée que lorsqu'on l'ouvre.
const Landing = lazy(() => import("./pages/Landing"));
const CommandCenter = lazy(() => import("./pages/CommandCenter"));
const Studio = lazy(() => import("./pages/Studio"));
const ScenarioLab = lazy(() => import("./pages/ScenarioLab"));
const Investigation = lazy(() => import("./pages/Investigation"));
const Replay = lazy(() => import("./pages/Replay"));
const Forest = lazy(() => import("./pages/Forest"));
const Arena = lazy(() => import("./pages/Arena"));
const Threshold = lazy(() => import("./pages/Threshold"));
const Explain = lazy(() => import("./pages/Explain"));
const About = lazy(() => import("./pages/About"));
const Executive = lazy(() => import("./pages/Executive"));
const Observatory = lazy(() => import("./pages/Observatory"));
const DataIntel = lazy(() => import("./pages/DataIntel"));
const Science = lazy(() => import("./pages/Science"));
const NeuralLab = lazy(() => import("./pages/NeuralLab"));
const Governance = lazy(() => import("./pages/Governance"));
const Login = lazy(() => import("./pages/Login"));

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ErrorBoundary>
        <Suspense fallback={<div className="p-6"><Skeleton height={320} /></div>}>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Login />} />
            <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
              <Route path="/executive" element={<Executive />} />
              <Route path="/observatory" element={<Observatory />} />
              <Route path="/data" element={<DataIntel />} />
              <Route path="/science" element={<Science />} />
              <Route path="/neural" element={<NeuralLab />} />
              <Route path="/governance" element={<Governance />} />
              <Route path="/command" element={<CommandCenter />} />
              <Route path="/studio" element={<Studio />} />
              <Route path="/scenarios" element={<ScenarioLab />} />
              <Route path="/investigation" element={<Investigation />} />
              <Route path="/replay" element={<Replay />} />
              <Route path="/forest" element={<Forest />} />
              <Route path="/arena" element={<Arena />} />
              <Route path="/threshold" element={<Threshold />} />
              <Route path="/explain" element={<Explain />} />
              <Route path="/about" element={<About />} />
              <Route path="*" element={<About notFound />} />
            </Route>
          </Routes>
        </Suspense>
      </ErrorBoundary>
    </MotionConfig>
  );
}
