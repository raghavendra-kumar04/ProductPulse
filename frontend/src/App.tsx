import { useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Sidebar } from "@/components/layout/Sidebar";
import { TopBar } from "@/components/layout/TopBar";
import { AiAssistant } from "@/pages/AiAssistant";
import { AspectAnalytics } from "@/pages/AspectAnalytics";
import { DecisionTracker } from "@/pages/DecisionTracker";
import { FeedbackInbox } from "@/pages/FeedbackInbox";
import { MemoryExplorer } from "@/pages/MemoryExplorer";
import { OverviewDashboard } from "@/pages/OverviewDashboard";

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  return (
    <BrowserRouter>
      <div className="flex min-h-screen bg-background">
        <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
        <div className="flex flex-1 flex-col min-w-0">
          <TopBar
            onMenuClick={() => setSidebarOpen(true)}
            onDataSeeded={() => setRefreshKey((k) => k + 1)}
          />
          <main className="flex-1 p-4 lg:p-6">
            <Routes>
              <Route path="/" element={<OverviewDashboard key={`ov-${refreshKey}`} />} />
              <Route path="/inbox" element={<FeedbackInbox key={`in-${refreshKey}`} />} />
              <Route path="/analytics" element={<AspectAnalytics key={`an-${refreshKey}`} />} />
              <Route path="/memory" element={<MemoryExplorer key={`me-${refreshKey}`} />} />
              <Route path="/decisions" element={<DecisionTracker key={`de-${refreshKey}`} />} />
              <Route path="/assistant" element={<AiAssistant key={`ai-${refreshKey}`} />} />
            </Routes>
          </main>
        </div>
      </div>
    </BrowserRouter>
  );
}
