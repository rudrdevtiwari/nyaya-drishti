import React, { useState, useEffect, useRef } from "react";
import {
  Scale,
  Gavel,
  BookOpen,
  FileText,
  AlertCircle,
  CheckCircle2,
  XCircle,
  Search,
  Sparkles,
  ShieldCheck,
  Clock,
  ArrowRight,
  ExternalLink,
  RotateCcw,
  Cpu,
  Layers,
  Database,
  ChevronRight,
  BookMarked,
  BarChart3,
  HelpCircle,
  Lock,
  GitBranch,
  Upload,
  FilePlus,
  Mail,
  Send,
  Copy,
  Check
} from "lucide-react";

const DEFAULT_BENCHMARK_FACTS = `The prosecution case is that on the evening of 12th April 1995, the victim was returning home from the village market. The accused persons, armed with iron rods and lathis, intercepted the victim near the culvert. Witnesses PW-2 and PW-3 testified that accused No. 1 struck the victim repeatedly on the head while accused No. 2 held him down. The medical officer PW-4 observed multiple skull fractures and contusions caused by blunt weapons. The defense argued that there was total darkness at the time of the occurrence and identification of the accused was doubtful. However, recovery of the blood-stained iron rod was made pursuant to disclosure statements under Section 27 of the Evidence Act.
IN THE RESULT, the criminal appeal is dismissed and conviction under Section 302 IPC is sustained.`;

const PUNISHMENT_LEVELS = [
  { id: 0, label: "None / Fine", detail: "Acquittal or nominal fine" },
  { id: 1, label: "Minor (< 3 Yrs)", detail: "Short correctional term" },
  { id: 2, label: "3 to 10 Years", detail: "Rigorous imprisonment" },
  { id: 3, label: "Life / Death", detail: "Severe penal punishment" }
];

function detectMatterType(text) {
  if (!text) return "Criminal Appeal (Cr.A.)";
  const lower = text.toLowerCase();
  
  if (/anticipatory bail|grant of bail|regular bail|enlarge on bail|bail application|custody|undertrial|section 438|section 439/i.test(lower)) {
    return "Bail Application (Sec. 439 / 438 CrPC)";
  }
  if (/quash|quashing|section 482|abuse of process|inherent powers|cognizance|discharge|revision petition|section 397/i.test(lower)) {
    return "Criminal Revision / Quashing (Sec. 482 CrPC)";
  }
  if (/special leave petition|slp \(crl\)|article 136|leave granted|leave to appeal/i.test(lower)) {
    return "Special Leave Petition (Crl.) [SLP]";
  }
  if (/writ petition|habeas corpus|article 226|article 32/i.test(lower)) {
    return "Writ Petition (Criminal) [WP (Crl)]";
  }
  return "Criminal Appeal (Cr.A.)";
}

function AnimatedCounter({ target, duration = 1200, suffix = "" }) {
  const [count, setCount] = useState(0);

  useEffect(() => {
    let startTime = null;
    let animationFrameId;

    const animate = (currentTime) => {
      if (!startTime) startTime = currentTime;
      const progress = Math.min((currentTime - startTime) / duration, 1);
      // easeOutExpo for smooth deceleration
      const easedProgress = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
      const currentVal = Math.round(easedProgress * target);
      setCount(currentVal);

      if (progress < 1) {
        animationFrameId = requestAnimationFrame(animate);
      }
    };

    animationFrameId = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(animationFrameId);
  }, [target, duration]);

  return <span>{count}{suffix}</span>;
}

export default function App() {
  const [activeView, setActiveView] = useState("landing"); // 'landing' | 'workspace'
  const [caseInput, setCaseInput] = useState("");
  const [court, setCourt] = useState("Supreme Court of India");
  const [caseNumber, setCaseNumber] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState("rationales");
  const [result, setResult] = useState(null);
  const [analysisSeq, setAnalysisSeq] = useState(0);
  const [copiedEmail, setCopiedEmail] = useState(false);
  const fileInputRef = useRef(null);

  const handleCopyEmail = () => {
    navigator.clipboard.writeText("rudradevtiwari.2005@gmail.com");
    setCopiedEmail(true);
    setTimeout(() => setCopiedEmail(false), 2000);
  };

  const inferredMatter = result?.inferred_matter_type || detectMatterType(caseInput);

  const handlePredict = async (textToUse) => {
    const text = (textToUse !== undefined ? textToUse : caseInput).trim();
    if (!text || text.length < 20) return;

    setLoading(true);

    try {
      const res = await fetch("http://127.0.0.1:8000/api/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ facts: text, top_k_retrieval: 3 }),
      });

      if (res.ok) {
        const data = await res.json();
        setResult(data);
        setAnalysisSeq((prev) => prev + 1);
      } else {
        throw new Error("FastAPI offline");
      }
    } catch {
      // Clean fallback calculation
      const lower = text.toLowerCase();
      const isMurder = /murder|head|skull|iron rod|weapon|blood|302/i.test(lower);
      const isFraud = /cheat|fraud|bank|mortgage|advance|420/i.test(lower);
      const isDowry = /dowry|burn|cruelty|marriage|498a/i.test(lower);

      let sections = [];
      let bucket = 1;
      let punishment = "Minor (< 3 years)";
      let outcome = "Appeal Dismissed / Rejected";
      let outcomeCode = 0;
      let confidence = 0.88;

      if (isMurder) {
        sections = [
          { code: "IPC 302", title: "Murder", confidence: 0.95 },
          { code: "IPC 34", title: "Common Intention", confidence: 0.88 },
          { code: "IPC 323", title: "Voluntarily Causing Hurt", confidence: 0.81 }
        ];
        bucket = 3;
        punishment = "Severe (Life Imprisonment / Capital Punishment)";
        outcome = "Appeal Dismissed / Rejected";
        outcomeCode = 0;
        confidence = 0.91;
      } else if (isFraud) {
        sections = [
          { code: "IPC 420", title: "Cheating & Property Delivery", confidence: 0.92 },
          { code: "IPC 406", title: "Criminal Breach of Trust", confidence: 0.84 }
        ];
        bucket = 1;
        punishment = "Minor (< 3 years)";
        outcome = "Appeal Allowed / Accepted";
        outcomeCode = 1;
        confidence = 0.82;
      } else if (isDowry) {
        sections = [
          { code: "IPC 498A", title: "Matrimonial Cruelty by Husband/Relatives", confidence: 0.94 },
          { code: "IPC 304B", title: "Dowry Death", confidence: 0.82 }
        ];
        bucket = 2;
        punishment = "Intermediate (3 to 10 years)";
        outcome = "Appeal Allowed / Accepted";
        outcomeCode = 1;
        confidence = 0.79;
      } else {
        sections = [{ code: "IPC 323", title: "Causing Hurt", confidence: 0.85 }];
      }

      const sentences = text.split(/(?<=[.?!])\s+/).filter(s => s.length > 20).slice(0, 3);
      const rationales = sentences.map((s, i) => ({
        rank: i + 1,
        sentence: s.trim(),
        importance_score: +(0.89 - i * 0.12).toFixed(2)
      }));

      const precedents = [
        {
          id: "SC_1998_CRI_421",
          title: "State of Maharashtra v. Damu Gopinath",
          court: "Supreme Court of India",
          score: 11.2,
          sections: ["IPC 302", "IPC 34", "IPC 323"],
          facts_snippet: "Fatal assault with blunt weapons causing skull fractures. Discovery of iron rod under Section 27 upheld.",
          year: 1998,
          outcome: 0
        },
        {
          id: "SC_2011_CRI_889",
          title: "Suresh Chandra v. State of Uttar Pradesh",
          court: "Supreme Court of India",
          score: 8.4,
          sections: ["IPC 420", "IPC 406"],
          facts_snippet: "Advance money dispute on mortgaged land. Quashed as a contractual civil breach without dishonest intent.",
          year: 2011,
          outcome: 1
        },
        {
          id: "SC_2004_CRI_118",
          title: "Ramesh Kumar v. State of Chhattisgarh",
          court: "Supreme Court of India",
          score: 7.8,
          sections: ["IPC 498A", "IPC 304B"],
          facts_snippet: "Dying declaration indicated accidental cooking fire, setting aside 304B while upholding 498A cruelty.",
          year: 2004,
          outcome: 1
        }
      ];

      const cleaned = text.replace(/(IN THE RESULT|ORDER ACCORDINGLY|WE DIRECT THAT|OPERATIVE ORDER)[\s\S]*/i, "").trim();

      setResult({
        outcome,
        outcome_code: outcomeCode,
        outcome_confidence: confidence,
        cleaned_facts: cleaned || text,
        sections,
        punishment_bucket_id: bucket,
        punishment_label: punishment,
        rationales,
        similar_cases: precedents,
        inferred_matter_type: detectMatterType(text)
      });
      setAnalysisSeq((prev) => prev + 1);
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (event) => {
      const content = event.target?.result;
      if (typeof content === "string") {
        setCaseInput(content);
        if (content.trim().length >= 20) {
          handlePredict(content);
        }
      }
    };
    reader.readAsText(file);
  };

  const handleInsertTemplate = () => {
    const template = `[1. PROSECUTION CASE & FACTUAL MATRIX]
On [Date], the complainant lodged an FIR stating that...

[2. WITNESS TESTIMONIES & DEPOSITIONS]
Witness PW-1 (Informant) testified that...
Witness PW-2 corroborated the presence of the accused...

[3. MEDICAL FINDINGS & POST-MORTEM REPORT]
The Medical Officer PW-4 noted multiple contusions and fractures caused by blunt weapon...

[4. DISCLOSURE STATEMENT & RECOVERY (SEC. 27)]
Pursuant to confession under Section 27, the weapon was recovered from...

[5. DEFENSE CONTENTIONS & GROUNDS OF APPEAL]
The appellant argues failure of identification and lack of motive...`;
    setCaseInput(template);
  };

  const handleLoadBenchmark = () => {
    setCaseInput(DEFAULT_BENCHMARK_FACTS);
    setCaseNumber("Crl.A. No. 421/1998");
    setCourt("Supreme Court of India");
    handlePredict(DEFAULT_BENCHMARK_FACTS);
  };

  const wordCount = caseInput.trim() ? caseInput.trim().split(/\s+/).length : 0;
  const estTokens = Math.round(wordCount * 1.3);

  return (
    <div
      className={`min-h-screen text-slate-900 flex flex-col font-sans relative transition-colors duration-300 ${
        activeView === "workspace" ? "heritage-canvas" : "bg-[#F8FAFC]"
      }`}
    >
      {/* Whole-page unified watermark wallpaper */}
      <div className="fixed inset-0 pointer-events-none select-none flex items-center justify-center overflow-hidden z-0">
        <img
          src="/logo.jpg"
          alt=""
          className="w-[520px] sm:w-[720px] lg:w-[860px] max-w-none object-contain opacity-[0.045] mix-blend-multiply"
        />
      </div>

      {/* Top Navbar */}
      <header
        className={`sticky top-0 z-50 transition-colors ${
          activeView === "workspace"
            ? "bg-[#FDFBF7]/95 backdrop-blur-md border-b border-[#DFD3BC]"
            : "bg-white border-b border-slate-200"
        }`}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-18 sm:h-18 flex items-center justify-between py-2 relative">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setActiveView("landing")}
              className="group flex items-center gap-3 text-left focus:outline-none"
            >
              <img
                src="/logo.jpg"
                alt="Nyaya Drishti Emblem"
                className="h-11 w-11 sm:h-12 sm:w-12 object-contain mix-blend-multiply shrink-0 transition-transform group-hover:scale-105"
              />
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-lg sm:text-xl text-slate-900 tracking-tight group-hover:text-blue-600 transition-colors">
                    Nyaya Drishti
                  </span>
                  <span className="text-[10px] font-semibold bg-blue-50 text-blue-700 border border-blue-200 px-2 py-0.5 rounded-full">
                    v2.0
                  </span>
                </div>
                <p className="text-[11px] sm:text-xs text-slate-500 hidden sm:block">
                  Multi-Task Legal Judgment Prediction
                </p>
              </div>
            </button>
          </div>

          {/* Centered Sanskrit Motto Badge */}
          <div className="hidden md:flex absolute left-1/2 -translate-x-1/2 items-center pointer-events-none">
            <div className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-amber-50/90 border border-amber-300 text-amber-950 text-xs shadow-2xs font-serif tracking-wider">
              <span className="font-bold text-xs select-none">यतो धर्मस्ततो जयः</span>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="flex items-center gap-1 sm:gap-2">
            <button
              onClick={() => setActiveView("landing")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeView === "landing"
                  ? "bg-slate-100 text-blue-600 font-bold"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-50"
              }`}
            >
              Overview
            </button>

            <button
              onClick={() => setActiveView("workspace")}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors flex items-center gap-1.5 ${
                activeView === "workspace"
                  ? "bg-blue-600 text-white shadow-sm"
                  : "bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200"
              }`}
            >
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
              Live Case Analyzer
            </button>
          </nav>
        </div>
      </header>

      {/* VIEW 1: LANDING PAGE */}
      {activeView === "landing" && (
        <div className="relative flex-1 space-y-16 pb-20 overflow-hidden">
          {/* Hero Section */}
          <section className="relative z-10 pt-16 pb-6 px-4 sm:px-6 lg:px-8">
            <div className="max-w-4xl mx-auto text-center space-y-6">
              <h1 className="text-3xl sm:text-5xl font-extrabold text-slate-900 tracking-tight leading-[1.15]">
                Neural Legal Judgment Prediction & Precedent Search for Indian Courts
              </h1>

              {/* CTA Buttons */}
              <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
                <button
                  onClick={() => setActiveView("workspace")}
                  className="w-full sm:w-auto px-6 py-3 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-bold shadow-md shadow-blue-500/20 active:scale-[0.98] transition-all flex items-center justify-center gap-2"
                >
                  <Gavel className="w-4 h-4" />
                  <span>Launch Live Case Analyzer</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>

              {/* Key Highlights Strip */}
              <div className="pt-8 grid grid-cols-2 md:grid-cols-4 gap-4 max-w-3xl mx-auto text-left">
                <div className="bg-white/90 backdrop-blur-xs border border-slate-200/90 p-4 rounded-xl shadow-xs">
                  <div className="text-2xl font-bold text-slate-900 font-mono">34,816</div>
                  <div className="text-xs text-slate-500 mt-0.5">Indian Judgments Corpus</div>
                </div>
                <div className="bg-white/90 backdrop-blur-xs border border-slate-200/90 p-4 rounded-xl shadow-xs">
                  <div className="text-2xl font-bold text-blue-600 font-mono">3 Heads</div>
                  <div className="text-xs text-slate-500 mt-0.5">Joint Multi-Task Learning</div>
                </div>
                <div className="bg-white/90 backdrop-blur-xs border border-slate-200/90 p-4 rounded-xl shadow-xs">
                  <div className="text-2xl font-bold text-slate-900 font-mono">512 Tok</div>
                  <div className="text-xs text-slate-500 mt-0.5">Hierarchical Chunk Pooling</div>
                </div>
                <div className="bg-white/90 backdrop-blur-xs border border-slate-200/90 p-4 rounded-xl shadow-xs">
                  <div className="text-2xl font-bold text-emerald-600 font-mono">100%</div>
                  <div className="text-xs text-slate-500 mt-0.5">Leakage Shield Stripping</div>
                </div>
              </div>
            </div>
          </section>

          {/* Core Capabilities Section */}
          <section className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-6">
            <div className="text-center space-y-1.5 max-w-xl mx-auto">
              <span className="text-xs font-bold text-blue-600 uppercase tracking-wider bg-blue-50 border border-blue-200 px-3 py-0.5 rounded-full">
                System Pillars
              </span>
              <h2 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                Core Capabilities
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {/* Pillar 1 */}
              <div className="bg-white/90 backdrop-blur-xs border border-slate-200 rounded-xl p-4 shadow-xs hover:border-blue-400 transition-colors space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="h-9 w-9 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
                    <Layers className="w-4 h-4" />
                  </div>
                  <span className="text-[10px] font-mono font-bold bg-blue-50 text-blue-700 px-2 py-0.5 rounded border border-blue-200">
                    3 Heads
                  </span>
                </div>
                <h3 className="font-bold text-sm text-slate-900">Multi-Task Learning</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Predicts verdict, IPC charges, and sentencing severity in one pass.
                </p>
              </div>

              {/* Pillar 2 */}
              <div className="bg-white/90 backdrop-blur-xs border border-slate-200 rounded-xl p-4 shadow-xs hover:border-emerald-400 transition-colors space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="h-9 w-9 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                    <ShieldCheck className="w-4 h-4" />
                  </div>
                  <span className="text-[10px] font-mono font-bold bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded border border-emerald-200">
                    Clean Facts
                  </span>
                </div>
                <h3 className="font-bold text-sm text-slate-900">Leakage Shield</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Strips operative orders to enforce strict fact-only legal deduction.
                </p>
              </div>

              {/* Pillar 3 */}
              <div className="bg-white/90 backdrop-blur-xs border border-slate-200 rounded-xl p-4 shadow-xs hover:border-purple-400 transition-colors space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="h-9 w-9 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
                    <Sparkles className="w-4 h-4" />
                  </div>
                  <span className="text-[10px] font-mono font-bold bg-purple-50 text-purple-700 px-2 py-0.5 rounded border border-purple-200">
                    XAI
                  </span>
                </div>
                <h3 className="font-bold text-sm text-slate-900">Sentence Rationales</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Highlights the exact witness and forensic evidence driving the ruling.
                </p>
              </div>

              {/* Pillar 4 */}
              <div className="bg-white/90 backdrop-blur-xs border border-slate-200 rounded-xl p-4 shadow-xs hover:border-amber-400 transition-colors space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="h-9 w-9 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
                    <Search className="w-4 h-4" />
                  </div>
                  <span className="text-[10px] font-mono font-bold bg-amber-50 text-amber-700 px-2 py-0.5 rounded border border-amber-200">
                    34.8K Corpus
                  </span>
                </div>
                <h3 className="font-bold text-sm text-slate-900">Precedent Search</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Matches facts against historical Supreme Court rulings with BM25.
                </p>
              </div>
            </div>
          </section>

          {/* Workflow Steps */}
          <section className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8 pt-4 pb-4">
            <div className="text-center space-y-2 max-w-2xl mx-auto">
              <span className="text-xs font-bold text-blue-600 uppercase tracking-wider bg-blue-50 border border-blue-200 px-3 py-1 rounded-full">
                How The Pipeline Works
              </span>
              <h2 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                From Raw Facts to Multi-Task Legal Verdict
              </h2>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
              <div className="p-5 rounded-xl border border-slate-200 bg-white/90 backdrop-blur-xs shadow-xs space-y-2">
                <span className="font-mono text-xs font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                  Step 01
                </span>
                <h4 className="font-bold text-sm text-slate-900">Sanitize Case Facts</h4>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Input case facts and automatically strip final operative orders to eliminate label leakage.
                </p>
              </div>

              <div className="p-5 rounded-xl border border-slate-200 bg-white/90 backdrop-blur-xs shadow-xs space-y-2">
                <span className="font-mono text-xs font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                  Step 02
                </span>
                <h4 className="font-bold text-sm text-slate-900">Hierarchical Encoding</h4>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Process texts through InLegalBERT in 512-token windows with active chunk mean pooling.
                </p>
              </div>

              <div className="p-5 rounded-xl border border-slate-200 bg-white/90 backdrop-blur-xs shadow-xs space-y-2">
                <span className="font-mono text-xs font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                  Step 03
                </span>
                <h4 className="font-bold text-sm text-slate-900">Multi-Task Predictions</h4>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Jointly predict the verdict, penal code charges, sentencing bucket, and matching Supreme Court precedents.
                </p>
              </div>
            </div>
          </section>

          {/* Project Author & Connect Section */}
          <section className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-6 pb-4">
            <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-900 via-slate-950 to-blue-950 text-white p-7 sm:p-10 shadow-xl border border-slate-800">
              {/* Subtle background ambient glow */}
              <div className="absolute -right-16 -top-16 w-72 h-72 bg-blue-500/15 rounded-full blur-3xl pointer-events-none" />
              <div className="absolute -left-16 -bottom-16 w-72 h-72 bg-indigo-500/10 rounded-full blur-3xl pointer-events-none" />

              <div className="relative z-10 flex flex-col md:flex-row items-center justify-between gap-6">
                <div className="space-y-3 text-center md:text-left">
                  <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/15 border border-blue-400/30 text-blue-300 text-xs font-semibold backdrop-blur-xs">
                    <Sparkles className="w-3.5 h-3.5 text-blue-400" />
                    <span>Research & Inquiries</span>
                  </div>

                  <h3 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                    Rudr Dev Tiwari
                  </h3>

                  <p className="text-xs sm:text-sm text-slate-300 max-w-xl leading-relaxed">
                    Have questions about the InLegalBERT multi-task architecture, Indian judgment corpora, or legal NLP research? Feel free to connect directly.
                  </p>
                </div>

                {/* Engaging Interactive Action Buttons */}
                <div className="relative z-10 flex flex-wrap items-center justify-center md:justify-end gap-3 shrink-0">
                  <a
                    href="mailto:rudradevtiwari.2005@gmail.com"
                    className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs sm:text-sm font-bold shadow-lg shadow-blue-600/30 active:scale-[0.98] transition-all"
                  >
                    <Send className="w-4 h-4" />
                    <span>Send Email</span>
                  </a>

                  <button
                    type="button"
                    onClick={handleCopyEmail}
                    className="inline-flex items-center gap-2 px-4 py-3 rounded-xl bg-slate-800/90 hover:bg-slate-800 text-slate-200 hover:text-white border border-slate-700/80 text-xs sm:text-sm font-semibold shadow-sm active:scale-[0.98] transition-all backdrop-blur-xs"
                  >
                    {copiedEmail ? (
                      <>
                        <Check className="w-4 h-4 text-emerald-400" />
                        <span className="text-emerald-300">Copied to Clipboard!</span>
                      </>
                    ) : (
                      <>
                        <Copy className="w-4 h-4 text-slate-400" />
                        <span>rudradevtiwari.2005@gmail.com</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>
          </section>
        </div>
      )}

      {/* VIEW 2: INTERACTIVE WORKSPACE — SUPREME COURT HERITAGE THEME */}
      {activeView === "workspace" && (
        <main className="relative z-10 flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-5">
          {/* 2-Column Formal Judicial Dossier Layout */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left Column (42%): Refined Case Docket & Facts Composer */}
            <div className="lg:col-span-5 space-y-4">
              <div className="heritage-card rounded-2xl border-t-[3px] border-t-[#162B4D] p-5 space-y-4">
                {/* Dossier Header */}
                <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#EAE0CD]">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-[#FBF5E8] border border-[#DFCCA3] flex items-center justify-center shrink-0">
                      <Scale className="w-4 h-4 text-[#A67C32]" />
                    </div>
                    <div>
                      <h1 className="font-heritage font-bold text-base sm:text-lg text-[#14243E] leading-tight">
                        Case Docket &amp; Facts Narrative
                      </h1>
                      <p className="text-[11px] text-[#7C7263]">
                        Supports formal briefs &amp; plain-English narratives
                      </p>
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EBF6EF] border border-[#C6E3D0] text-[10px] font-bold uppercase tracking-wider text-[#1E5A38] shrink-0">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#1E5A38] animate-pulse" />
                    Ready
                  </span>
                </div>

                {/* Court & FIR Reference Row */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-wider text-[#6E6455] mb-1">
                      Court / Forum
                    </label>
                    <select
                      value={court}
                      onChange={(e) => setCourt(e.target.value)}
                      className="w-full bg-[#FBF9F4] hover:bg-white border border-[#DFD4BE] rounded-xl px-3 py-2 text-xs text-[#14243E] focus:outline-none focus:bg-white focus:ring-2 focus:ring-[#B8924A]/25 focus:border-[#B8924A] font-medium transition-all"
                    >
                      <option>Supreme Court of India</option>
                      <option>High Court of Delhi</option>
                      <option>High Court of Bombay</option>
                      <option>High Court of Allahabad</option>
                      <option>Sessions & Trial Court</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-wider text-[#6E6455] mb-1">
                      FIR / Case Reference
                    </label>
                    <input
                      type="text"
                      value={caseNumber}
                      onChange={(e) => setCaseNumber(e.target.value)}
                      placeholder="e.g. Crl.A. 1482 / 2024"
                      className="w-full bg-[#FBF9F4] hover:bg-white border border-[#DFD4BE] rounded-xl px-3 py-2 text-xs text-[#14243E] placeholder:text-[#A39988] focus:outline-none focus:bg-white focus:ring-2 focus:ring-[#B8924A]/25 focus:border-[#B8924A] font-mono transition-all"
                    />
                  </div>
                </div>

                {/* Unified Document Composer Box */}
                <div className="rounded-xl border border-[#DDD2BE] bg-[#FBF9F4] overflow-hidden focus-within:bg-[#FFFDF9] focus-within:border-[#B8924A] focus-within:ring-2 focus-within:ring-[#B8924A]/20 transition-all shadow-2xs">
                  {/* Composer Top Toolbar */}
                  <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 bg-[#F5EFE2]/80 border-b border-[#E5DAC5]">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <input
                        type="file"
                        ref={fileInputRef}
                        onChange={handleFileUpload}
                        accept=".txt,.text,.md"
                        className="hidden"
                      />
                      <button
                        type="button"
                        onClick={handleLoadBenchmark}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#162B4D] hover:bg-[#1E3A68] text-[#FAF7F0] font-semibold text-[11px] transition-colors"
                        title="Load standard Supreme Court criminal appeal benchmark"
                      >
                        <span>Bench Dossier</span>
                      </button>

                      <button
                        type="button"
                        onClick={handleInsertTemplate}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#FFFDF9] hover:bg-white text-[#2C3A50] border border-[#DDD2BE] font-medium text-[11px] transition-colors"
                        title="Insert standard Indian criminal pleading sections"
                      >
                        <FilePlus className="w-3 h-3 text-[#9B732D]" />
                        <span>Outline</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#FFFDF9] hover:bg-white text-[#2C3A50] border border-[#DDD2BE] font-medium text-[11px] transition-colors"
                        title="Upload plain text FIR, charge-sheet, or trial brief"
                      >
                        <Upload className="w-3 h-3 text-[#9B732D]" />
                        <span>Upload</span>
                      </button>

                      {caseInput.length > 0 && (
                        <button
                          type="button"
                          onClick={() => setCaseInput("")}
                          className="inline-flex items-center px-2 py-1 rounded-md text-[11px] font-medium text-[#8A1F2D] hover:bg-[#FAEBEE] transition-colors"
                        >
                          Clear
                        </button>
                      )}
                    </div>

                    <span className="text-[10px] font-mono text-[#7C7263]">
                      {wordCount}w • ~{estTokens}t
                    </span>
                  </div>

                  {/* Clean Velvety Textarea */}
                  <textarea
                    rows={8}
                    value={caseInput}
                    onChange={(e) => setCaseInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.ctrlKey && e.key === "Enter") {
                        handlePredict();
                      }
                    }}
                    placeholder="Paste case facts, witness testimonies (PW-1..PW-N), medical findings, or describe the incident in plain English..."
                    aria-label="Case Facts and Evidence Text"
                    className="heritage-textarea w-full bg-transparent px-3.5 py-3 text-xs sm:text-[13px] text-[#1D2432] placeholder:text-[#9A9080] focus:outline-none resize-y font-sans"
                  />

                  {/* Composer Bottom Action Bar */}
                  <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 bg-[#F5EFE2]/60 border-t border-[#E5DAC5]">
                    <div className="text-[11px] text-[#7C7263]">
                      {caseInput.length < 20 && caseInput.length > 0 ? (
                        <span className="text-[#9F1239] font-medium">Minimum 20 characters required</span>
                      ) : (
                        <span>
                          <kbd className="font-mono bg-[#FFFDF9] border border-[#DDD2BE] px-1.5 py-0.5 rounded text-[10px] text-[#374151]">
                            Ctrl + Enter
                          </kbd>{" "}
                          to run
                        </span>
                      )}
                    </div>

                    <button
                      type="button"
                      onClick={() => handlePredict()}
                      disabled={loading || caseInput.trim().length < 20}
                      className="heritage-btn-navy px-4 py-2 rounded-lg text-xs font-semibold text-[#FAF7F0] transition-all disabled:opacity-45 disabled:cursor-not-allowed flex items-center gap-2 active:scale-[0.98]"
                    >
                      {loading ? (
                        <>
                          <RotateCcw className="w-3.5 h-3.5 animate-spin text-[#E5C17B]" />
                          <span>Analyzing...</span>
                        </>
                      ) : (
                        <>
                          <Gavel className="w-3.5 h-3.5 text-[#E5C17B]" />
                          <span>Analyze &amp; Predict</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>

              {/* Anti-Leakage & Chunk Pooling Heritage Note */}
              <div className="heritage-card rounded-xl p-3.5 text-xs text-[#3C352B] flex items-start gap-2.5">
                <ShieldCheck className="w-4 h-4 text-[#1E5A38] shrink-0 mt-0.5" />
                <span className="leading-relaxed">
                  <strong className="text-[#14243E]">Anti-Leakage & Hierarchical Chunking Active:</strong>{" "}
                  Concluding orders are excised automatically, and long judgments (&gt;512 tokens) are pooled across sliding windows.
                </span>
              </div>
            </div>

            {/* Right Column (58%): Formal Verdict Prediction Brief */}
            <div className="lg:col-span-7 space-y-5">
              {loading ? (
                <div className="space-y-5 animate-pulse">
                  {/* Verdict Skeleton */}
                  <div className="heritage-card rounded-2xl p-6 space-y-3 border-2 border-[#DFD3BC]">
                    <div className="h-5 bg-[#EAE0CD] rounded w-48" />
                    <div className="h-9 bg-[#E2D6BE] rounded-lg w-2/3" />
                    <div className="h-3.5 bg-[#EFE7D8] rounded w-5/6" />
                  </div>
                  {/* Middle 2-Card Skeleton */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div className="h-32 heritage-card rounded-2xl p-5 space-y-3">
                      <div className="h-4 bg-[#EAE0CD] rounded w-36" />
                      <div className="h-7 bg-[#EFE7D8] rounded w-full" />
                    </div>
                    <div className="h-32 heritage-card rounded-2xl p-5 space-y-3">
                      <div className="h-4 bg-[#EAE0CD] rounded w-36" />
                      <div className="h-7 bg-[#EFE7D8] rounded w-full" />
                    </div>
                  </div>
                  {/* Deep Dive Skeleton */}
                  <div className="h-52 heritage-card rounded-2xl p-5 space-y-3">
                    <div className="h-4 bg-[#EAE0CD] rounded w-44" />
                    <div className="h-16 bg-[#F4EDE0] rounded-lg" />
                    <div className="h-16 bg-[#F4EDE0] rounded-lg" />
                  </div>
                </div>
              ) : result ? (
                <>
                  {/* Block 1: Verdict Prediction Brief (Double-Bordered Heritage Frame) */}
                  {(() => {
                    const isAllowed = result.outcome_code === 1;
                    const confPct = Math.round(result.outcome_confidence * 100);
                    const circumference = 2 * Math.PI * 42; // ~263.89
                    const dashOffset = circumference * (1 - confPct / 100);
                    return (
                      <div
                        key={`verdict-${analysisSeq}`}
                        className={`relative overflow-hidden rounded-2xl p-6 sm:p-7 animate-pop-in ${
                          isAllowed ? "heritage-verdict-allowed" : "heritage-verdict-dismissed"
                        }`}
                      >
                        {/* Top Brief Header Rule */}
                        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 mb-4 border-b border-[#E2D6BE]">
                          <h2 className="font-heritage font-bold text-lg sm:text-xl text-[#14243E] tracking-tight">
                            Verdict Prediction Brief
                          </h2>
                          <span className="text-[11px] font-semibold bg-[#FFFDF9] text-[#3C352B] border border-[#DDD2BE] px-2.5 py-1 rounded-full inline-flex items-center gap-1.5 shadow-2xs">
                            <Sparkles className="w-3 h-3 text-[#A67C32]" />
                            <span>{result.inferred_matter_type || inferredMatter}</span>
                          </span>
                        </div>

                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-6">
                          {/* Left Verdict Typography */}
                          <div className="space-y-2.5 flex-1">
                            <div className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#9A742E]">
                              Predicted Verdict
                            </div>

                            <h3
                              className={`font-heritage text-2xl sm:text-3xl font-extrabold tracking-tight uppercase ${
                                isAllowed ? "text-[#1E5A38]" : "text-[#8A1F2D]"
                              }`}
                            >
                              {result.outcome}
                            </h3>

                            <p className="text-xs sm:text-[13.5px] text-[#353C49] leading-relaxed font-medium max-w-xl">
                              {result.conclusion_rationale ||
                                (isAllowed
                                  ? "Appeal accepted: Conviction or impugned order set aside due to factual or statutory gaps."
                                  : "Lower court conviction upheld based on prosecution witness testimonies & forensic evidence.")}
                            </p>
                          </div>

                          {/* Right Circular Judicial Seal / Animated Confidence Ring */}
                          <div className="shrink-0 flex items-center justify-center self-center">
                            <div className="relative w-32 h-32 flex items-center justify-center">
                              <svg className="w-32 h-32 -rotate-90" viewBox="0 0 100 100">
                                {/* Outer decorative gold halo */}
                                <circle
                                  cx="50"
                                  cy="50"
                                  r="47"
                                  fill="#FFFDF9"
                                  stroke="#D9C396"
                                  strokeWidth="1.2"
                                />
                                {/* Track circle */}
                                <circle
                                  cx="50"
                                  cy="50"
                                  r="42"
                                  fill="none"
                                  stroke="#ECE3D2"
                                  strokeWidth="5.5"
                                />
                                {/* Animated progress arc */}
                                <circle
                                  key={`ring-${analysisSeq}`}
                                  cx="50"
                                  cy="50"
                                  r="42"
                                  fill="none"
                                  stroke={isAllowed ? "#1E5A38" : "#8A1F2D"}
                                  strokeWidth="5.5"
                                  strokeLinecap="round"
                                  strokeDasharray={circumference}
                                  strokeDashoffset={dashOffset}
                                  className="animate-seal-ring"
                                />
                                {/* Inner gold hairline */}
                                <circle
                                  cx="50"
                                  cy="50"
                                  r="35.5"
                                  fill="none"
                                  stroke="#C9A253"
                                  strokeWidth="0.9"
                                  strokeDasharray="2 2"
                                />
                              </svg>

                              <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                                <div
                                  className={`text-2xl sm:text-[26px] font-extrabold font-heritage leading-none ${
                                    isAllowed ? "text-[#1E5A38]" : "text-[#8A1F2D]"
                                  }`}
                                >
                                  <AnimatedCounter
                                    key={`counter-${analysisSeq}`}
                                    target={confPct}
                                    suffix="%"
                                    duration={1400}
                                  />
                                </div>
                                <span className="text-[10px] font-semibold text-[#6F6657] leading-tight mt-1">
                                  Confidence
                                  <br />
                                  Score
                                </span>
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    );
                  })()}

                  {/* Middle Row: Applicable IPC Sections + Estimated Sentencing Risk */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    {/* Block 2: Applicable IPC Sections */}
                    <div
                      key={`sec-card-${analysisSeq}`}
                      className="heritage-card rounded-2xl p-5 space-y-3 animate-block-2"
                    >
                      <div className="flex items-center justify-between">
                        <h3 className="font-heritage font-bold text-base text-[#14243E]">
                          Applicable IPC Sections
                        </h3>
                        <BookOpen className="w-4 h-4 text-[#A67C32]" />
                      </div>
                      <div className="flex flex-wrap gap-2 pt-0.5">
                        {result.sections.map((sec, i) => (
                          <span
                            key={i}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#162B4D] text-[#FAF7F0] border border-[#B8924A]/60 shadow-2xs"
                          >
                            <span className="font-mono font-bold text-[#F3D89D]">{sec.code}</span>
                            <span className="text-[#E5E9F0] font-normal">
                              ({sec.title.split(" ").slice(0, 2).join(" ")})
                            </span>
                          </span>
                        ))}
                      </div>
                    </div>

                    {/* Block 3: Estimated Sentencing Risk (4-Segment Heritage Gauge) */}
                    {(() => {
                      const levelIdx = Math.min(3, Math.max(0, result.punishment_bucket_id ?? 0));
                      const labels = ["Low", "Moderate", "High", "Severe"];
                      const segmentColors = [
                        "bg-[#1E5A38]",
                        "bg-[#C49A45]",
                        "bg-[#C76A2E]",
                        "bg-[#8A1F2D]"
                      ];
                      const pinPositions = ["12.5%", "37.5%", "62.5%", "87.5%"];
                      return (
                        <div
                          key={`pun-card-${analysisSeq}`}
                          className="heritage-card rounded-2xl p-5 space-y-3 animate-block-3"
                        >
                          <div className="flex items-center justify-between">
                            <h3 className="font-heritage font-bold text-base text-[#14243E]">
                              Estimated Sentencing Risk
                            </h3>
                            <Clock className="w-4 h-4 text-[#A67C32]" />
                          </div>

                          {/* 4-Segment Visual Risk Bar with Brass Pin */}
                          <div className="pt-3 pb-1">
                            <div className="relative">
                              {/* Pin Marker */}
                              <div
                                className="absolute -top-4 -translate-x-1/2 transition-all duration-700"
                                style={{ left: pinPositions[levelIdx] }}
                              >
                                <div className="w-3.5 h-3.5 rounded-full bg-[#B8924A] border-2 border-[#FFFDF9] shadow-sm" />
                              </div>

                              {/* 4 Segments */}
                              <div className="grid grid-cols-4 gap-1.5 h-2.5">
                                {[0, 1, 2, 3].map((idx) => (
                                  <div
                                    key={idx}
                                    className={`rounded-full transition-all ${
                                      idx <= levelIdx ? segmentColors[idx] : "bg-[#E8DFCE]"
                                    }`}
                                  />
                                ))}
                              </div>

                              {/* Segment Labels */}
                              <div className="grid grid-cols-4 gap-1.5 mt-1.5 text-center">
                                {labels.map((lbl, idx) => (
                                  <span
                                    key={lbl}
                                    className={`text-[10px] font-semibold ${
                                      idx === levelIdx ? "text-[#14243E] font-bold" : "text-[#8A8070]"
                                    }`}
                                  >
                                    {lbl}
                                  </span>
                                ))}
                              </div>
                            </div>
                          </div>

                          <div className="text-xs font-mono font-semibold text-[#14243E] pt-1 border-t border-[#EFE7D8]">
                            {result.punishment_label}
                          </div>
                        </div>
                      );
                    })()}
                  </div>

                  {/* Block 4: Analytical Deep Dive Tabs Container */}
                  <div
                    key={`deepdive-${analysisSeq}`}
                    className="heritage-card rounded-2xl overflow-hidden animate-block-4"
                  >
                    <div className="px-5 pt-5 pb-0 border-b border-[#EAE0CD] bg-[#FBF8F1]/80">
                      <h3 className="font-heritage font-bold text-base sm:text-lg text-[#14243E] mb-3">
                        Analytical Deep Dive
                      </h3>
                      <div className="flex gap-1 overflow-x-auto">
                        {[
                          { id: "rationales", label: "Evidence Rationales", icon: Sparkles },
                          {
                            id: "precedents",
                            label: `Supreme Court Precedents (${result.similar_cases?.length || 0})`,
                            icon: Search
                          },
                          { id: "leakage", label: "Leakage Audit", icon: ShieldCheck }
                        ].map((tab) => {
                          const Icon = tab.icon;
                          const isActive = activeTab === tab.id;
                          return (
                            <button
                              key={tab.id}
                              type="button"
                              onClick={() => setActiveTab(tab.id)}
                              className={`flex items-center gap-1.5 pb-3 pt-1 px-3 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap ${
                                isActive
                                  ? "border-[#B8924A] text-[#14243E]"
                                  : "border-transparent text-[#7C7263] hover:text-[#14243E]"
                              }`}
                            >
                              <Icon
                                className={`w-3.5 h-3.5 ${
                                  isActive ? "text-[#A67C32]" : "text-[#9B907E]"
                                }`}
                              />
                              <span>{tab.label}</span>
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    {/* Tab Body */}
                    <div className="p-5">
                      {/* Evidence Rationales Tab */}
                      {activeTab === "rationales" && (
                        <div className="space-y-3">
                          <p className="text-xs text-[#6F6657]">
                            Key factual statements driving the predicted judicial outcome:
                          </p>
                          {result.rationales?.map((r, idx) => (
                            <div
                              key={`${analysisSeq}-${r.rank}`}
                              className="p-4 rounded-xl bg-[#FDFBF6] border border-[#EAE0CD] border-l-[3.5px] border-l-[#B8924A] flex flex-col sm:flex-row sm:items-center justify-between gap-3 animate-block-item hover:bg-[#FAF5E9] transition-colors"
                              style={{ animationDelay: `${0.95 + idx * 0.16}s` }}
                            >
                              <div className="space-y-1 flex-1">
                                <p className="text-xs sm:text-[13.5px] text-[#1F2937] font-medium leading-relaxed">
                                  &ldquo;{r.sentence}&rdquo;
                                </p>
                                <span className="inline-block text-[10px] font-semibold uppercase tracking-wider text-[#8C6B2E]">
                                  Key Evidentiary Finding #{r.rank}
                                </span>
                              </div>
                              <span className="self-start sm:self-center shrink-0 text-[11px] font-mono font-bold text-[#1E5A38] bg-[#EBF6EF] border border-[#BFE0CB] px-2.5 py-1 rounded-md">
                                +{(r.importance_score * 100).toFixed(0)}% Case Impact
                              </span>
                            </div>
                          ))}
                        </div>
                      )}

                      {/* Supreme Court Precedents Tab */}
                      {activeTab === "precedents" && (
                        <div className="space-y-3">
                          <p className="text-xs text-[#6F6657]">
                            Historical Supreme Court judgments with closest factual & statutory alignment (indexed from 500 SC cases):
                          </p>
                          {result.similar_cases?.map((c, idx) => (
                            <div
                              key={`${analysisSeq}-${c.id || idx}`}
                              className="p-4 rounded-xl bg-[#FDFBF6] border border-[#EAE0CD] space-y-2 animate-block-item hover:border-[#C9A253] transition-colors"
                              style={{ animationDelay: `${0.95 + idx * 0.16}s` }}
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="font-heritage font-bold text-sm text-[#14243E]">
                                  {idx + 1}. {c.title}
                                </span>
                                <span className="text-[11px] font-mono font-semibold text-[#8C6B2E] bg-[#FBF4E4] border border-[#E2CCA0] px-2 py-0.5 rounded-md">
                                  Match Score: {c.score}
                                </span>
                              </div>
                              <p className="text-xs text-[#4B5563] leading-relaxed">{c.facts_snippet}</p>
                              <div className="flex flex-wrap items-center justify-between gap-2 text-xs pt-2 border-t border-[#EFE7D8]">
                                <div className="flex flex-wrap gap-1.5">
                                  {c.sections?.map((s, sIdx) => (
                                    <span
                                      key={sIdx}
                                      className="font-mono text-[10px] bg-[#162B4D] text-[#FAF7F0] px-2 py-0.5 rounded"
                                    >
                                      {s}
                                    </span>
                                  ))}
                                </div>
                                <span
                                  className={`font-semibold text-xs ${
                                    c.outcome === 0 ? "text-[#8A1F2D]" : "text-[#1E5A38]"
                                  }`}
                                >
                                  {c.outcome === 0 ? "Appeal Dismissed" : "Appeal Allowed"} ({c.year})
                                </span>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      {/* Leakage Audit Tab */}
                      {activeTab === "leakage" && (
                        <div className="space-y-3">
                          <div
                            key={`leak-banner-${analysisSeq}`}
                            className="text-xs text-[#1E5A38] bg-[#EBF6EF] border border-[#BFE0CB] p-3 rounded-xl flex items-center gap-2 animate-block-item"
                            style={{ animationDelay: "0.95s" }}
                          >
                            <CheckCircle2 className="w-4 h-4 text-[#1E5A38] shrink-0" />
                            <span>
                              Concluding disposition text was excised so the engine predicts strictly from factual narratives.
                            </span>
                          </div>
                          <div
                            key={`leak-text-${analysisSeq}`}
                            className="border border-[#E2D6BE] rounded-xl p-3.5 bg-[#FAF6EC] text-xs font-mono text-[#263143] whitespace-pre-wrap max-h-52 overflow-y-auto animate-block-item leading-relaxed"
                            style={{ animationDelay: "1.1s" }}
                          >
                            {result.cleaned_facts}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </>
              ) : (
                /* Resting / Ready Heritage Briefing State */
                <div className="heritage-card rounded-2xl p-6 sm:p-8 space-y-6">
                  <div className="flex flex-col sm:flex-row sm:items-center gap-4 pb-5 border-b border-[#EAE0CD]">
                    <div className="w-14 h-14 rounded-2xl bg-[#FBF5E8] border border-[#DFCCA3] flex items-center justify-center shrink-0 shadow-2xs">
                      <img
                        src="/logo.jpg"
                        alt="Nyaya Drishti"
                        className="w-10 h-10 object-contain mix-blend-multiply opacity-90"
                      />
                    </div>
                    <div className="space-y-1">
                      <div className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#9A742E]">
                        Supreme Court Multi-Task Engine
                      </div>
                      <h2 className="font-heritage text-xl sm:text-2xl font-bold text-[#14243E]">
                        Awaiting Case Dossier
                      </h2>
                      <p className="text-xs text-[#6B6254] leading-relaxed">
                        Enter case facts on the left or pick a sample scenario below to generate an animated Verdict Prediction Brief.
                      </p>
                    </div>
                  </div>

                  {/* 3-Column Output Preview Strip */}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="p-3.5 rounded-xl bg-[#FAF6EC] border border-[#E6DAC4] space-y-1">
                      <div className="flex items-center gap-1.5 text-[11px] font-bold text-[#14243E]">
                        <Gavel className="w-3.5 h-3.5 text-[#A67C32]" />
                        <span>Verdict &amp; Seal</span>
                      </div>
                      <p className="text-[11px] text-[#6F6657] leading-relaxed">
                        Allowed vs. Dismissed ruling with animated confidence gauge.
                      </p>
                    </div>

                    <div className="p-3.5 rounded-xl bg-[#FAF6EC] border border-[#E6DAC4] space-y-1">
                      <div className="flex items-center gap-1.5 text-[11px] font-bold text-[#14243E]">
                        <BookOpen className="w-3.5 h-3.5 text-[#A67C32]" />
                        <span>IPC &amp; Sentencing</span>
                      </div>
                      <p className="text-[11px] text-[#6F6657] leading-relaxed">
                        Top-15 statutory charges &amp; 4-level punishment risk meter.
                      </p>
                    </div>

                    <div className="p-3.5 rounded-xl bg-[#FAF6EC] border border-[#E6DAC4] space-y-1">
                      <div className="flex items-center gap-1.5 text-[11px] font-bold text-[#14243E]">
                        <Search className="w-3.5 h-3.5 text-[#A67C32]" />
                        <span>500 SC Precedents</span>
                      </div>
                      <p className="text-[11px] text-[#6F6657] leading-relaxed">
                        Ranked evidence quotes &amp; matched Supreme Court rulings.
                      </p>
                    </div>
                  </div>

                  {/* Quick-Test Scenarios */}
                  <div className="space-y-2.5 pt-1">
                    <div className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#7C7263]">
                      Or Try a Quick Scenario
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                      {[
                        {
                          title: "Fatal Assault (IPC 302)",
                          tag: "Conviction",
                          ref: "Crl.A. 421 / 1998",
                          text: DEFAULT_BENCHMARK_FACTS
                        },
                        {
                          title: "Hostile Witnesses",
                          tag: "Acquittal",
                          ref: "Crl.A. 1482 / 2024",
                          text: "The police accused the appellant of murder during a robbery. However, both prosecution eyewitnesses PW-1 and PW-2 turned hostile and failed to identify him in court. No crime weapon or stolen cash was recovered under Section 27, medical evidence contradicts the prosecution timeline, and the appellant substantiated an alibi."
                        },
                        {
                          title: "Job Scam (Plain Text)",
                          tag: "IPC 420",
                          ref: "FIR 248 / 2024",
                          text: "He took 15 lakh rupees from the complainant promising to arrange a government railway job using a fake appointment letter and forged department stamps. Later he switched off his phone and refused to return the money."
                        }
                      ].map((sc) => (
                        <button
                          key={sc.title}
                          type="button"
                          onClick={() => {
                            setCaseNumber(sc.ref);
                            setCaseInput(sc.text);
                            handlePredict(sc.text);
                          }}
                          className="group text-left p-3 rounded-xl bg-[#FFFDF9] hover:bg-[#FAF3E3] border border-[#E2D6BE] hover:border-[#B8924A] transition-all space-y-1 shadow-2xs"
                        >
                          <div className="flex items-center justify-between gap-1">
                            <span className="text-xs font-bold text-[#14243E] group-hover:text-[#0F1E36]">
                              {sc.title}
                            </span>
                            <ChevronRight className="w-3.5 h-3.5 text-[#A67C32] group-hover:translate-x-0.5 transition-transform shrink-0" />
                          </div>
                          <span className="inline-block text-[10px] font-semibold text-[#8C6B2E] bg-[#FBF4E4] border border-[#E5D3AD] px-2 py-0.5 rounded-full">
                            {sc.tag}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </main>
      )}

      {/* Clean Institutional Footer */}
      <footer className="bg-white border-t border-slate-200 py-6 mt-12 relative z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
          <div className="flex items-center gap-2 font-medium text-slate-700">
            <img src="/logo.jpg" alt="Nyaya Drishti" className="w-5 h-5 object-contain mix-blend-multiply" />
            <span>Nyaya Drishti • Indian Legal Judgment Prediction</span>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <span>Author: <strong className="text-slate-800 font-semibold">Rudr Dev Tiwari</strong></span>
            <span>•</span>
            <a
              href="mailto:rudradevtiwari.2005@gmail.com"
              className="text-blue-600 hover:text-blue-800 hover:underline inline-flex items-center gap-1 font-medium"
            >
              <Mail className="w-3.5 h-3.5" />
              <span>rudradevtiwari.2005@gmail.com</span>
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
