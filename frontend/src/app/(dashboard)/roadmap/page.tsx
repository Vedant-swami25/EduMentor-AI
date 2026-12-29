"use client";

import Header from "@/components/dashboard/Header";
import StudyPlanBuilder from "@/components/roadmap/StudyPlanBuilder";

export default function RoadmapPage() {
  return (
    <>
      <Header title="Study Roadmap" />
      <div className="px-4 md:px-8 py-6 md:py-10 max-w-5xl mx-auto">
        <StudyPlanBuilder />
      </div>
    </>
  );
}
