import { Footer } from "./components/Footer";
import { Header } from "./components/Header";
import { LandingPage } from "./pages/LandingPage";

export default function App() {
  return (
    <div className="app-shell">
      <Header />
      <LandingPage />
      <Footer />
    </div>
  );
}
