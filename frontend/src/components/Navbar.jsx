import React from "react";
import { Scale, Moon, Sun, ShieldCheck, Sparkles, Code2 } from "lucide-react";
import { Button } from "./ui/button";
import { Badge } from "./ui/badge";

export function Navbar({ isDark, onToggleDark }) {
  return (
    <header className="sticky top-0 z-50 w-full border-b border-border/70 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="max-w-7xl mx-auto flex h-16 items-center justify-between px-4 sm:px-8">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-md shadow-primary/20">
            <Scale className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold text-lg sm:text-xl tracking-tight text-foreground">
                Nyaya Drishti
              </span>
              <Badge variant="purple" className="hidden sm:inline-flex text-[10px] py-0 px-2">
                <Sparkles className="w-3 h-3 mr-1" /> Multi-Task LJP
              </Badge>
            </div>
            <p className="text-xs text-muted-foreground hidden sm:block">
              Neural Legal Judgment Prediction & Precedent Retrieval for Indian Courts
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <div className="hidden md:flex items-center gap-2 text-xs text-muted-foreground border border-border px-3 py-1.5 rounded-lg bg-card/60">
            <ShieldCheck className="w-4 h-4 text-emerald-500" />
            <span>InLegalBERT (law-ai)</span>
            <span className="text-border">•</span>
            <span className="text-emerald-500 font-medium">Colab T4 Ready</span>
          </div>

          <a
            href="https://github.com/rudrdevtiwari/nyaya-drishti"
            target="_blank"
            rel="noreferrer"
          >
            <Button variant="outline" size="sm" className="gap-2 text-xs">
              <Code2 className="w-4 h-4" />
              <span className="hidden sm:inline">GitHub</span>
            </Button>
          </a>

          <Button
            variant="ghost"
            size="icon"
            onClick={onToggleDark}
            aria-label="Toggle theme"
            className="rounded-lg"
          >
            {isDark ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
          </Button>
        </div>
      </div>
    </header>
  );
}
