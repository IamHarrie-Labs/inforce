import Hero from './components/Hero'
import QuoteSection from './components/QuoteSection'
import HowItWorks from './components/HowItWorks'
import Proof from './components/Proof'
import Replay from './components/Replay'
import Footer from './components/Footer'
import { useData } from './useData'

export default function App() {
  const n = useData()
  return (
    <div className="bg-[#0a0608]">
      <Hero />
      <QuoteSection />
      <HowItWorks />
      <Proof n={n} />
      <Replay n={n} />
      <Footer />
    </div>
  )
}
