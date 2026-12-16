import React, { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./services/api";
import type { Collection, ViewerTarget } from "./types";
import { Layout } from "./components/Layout";
import { PdfViewerModal } from "./components/PdfViewerModal";
import { LandingPage } from "./pages/LandingPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { SummaryWorkspacePage } from "./pages/SummaryWorkspacePage";
import { AskAIPage } from "./pages/AskAIPage";
import { ContradictionsPage } from "./pages/ContradictionsPage";
import { SearchExplorerPage } from "./pages/SearchExplorerPage";
import { EvaluationPage } from "./pages/EvaluationPage";

const PAGE_TITLES: Record<string, string> = {
  "/": "VeritasDoc AI — Document Intelligence Platform",
  "/dashboard": "Dashboard | VeritasDoc AI",
  "/documents": "Document Management | VeritasDoc AI",
  "/summaries": "AI Summary Workspace | VeritasDoc AI",
  "/ask": "Ask AI | VeritasDoc AI",
  "/contradictions": "Contradiction Detection | VeritasDoc AI",
  "/search": "Search Explorer | VeritasDoc AI",
  "/evaluation": "Performance & Evaluation | VeritasDoc AI",
};

const AppShell: React.FC = () => {
  const location = useLocation();
  const [collections, setCollections] = useState<Collection[]>([]);
  const [selectedCollectionId, setSelectedCollectionId] = useState<string>("");
  const [viewerTarget, setViewerTarget] = useState<ViewerTarget | null>(null);

  const refreshCollections = async () => {
    try {
      const cols = await api.listCollections();
      setCollections(cols);
      if (cols.length > 0 && !cols.some((c) => c.id === selectedCollectionId)) {
        setSelectedCollectionId(cols[0].id);
      }
    } catch {
      // backend may be starting up
    }
  };

  useEffect(() => {
    refreshCollections();
  }, []);

  useEffect(() => {
    document.title = PAGE_TITLES[location.pathname] || "VeritasDoc AI";
  }, [location.pathname]);

  if (location.pathname === "/") {
    return <LandingPage />;
  }

  return (
    <>
      <Layout
        collections={collections}
        selectedCollectionId={selectedCollectionId}
        onSelectCollection={setSelectedCollectionId}
      >
        <Routes>
          <Route path="/dashboard" element={<DashboardPage selectedCollectionId={selectedCollectionId} />} />
          <Route
            path="/documents"
            element={
              <DocumentsPage
                collections={collections}
                selectedCollectionId={selectedCollectionId}
                onSelectCollection={setSelectedCollectionId}
                onCollectionsChanged={refreshCollections}
                onOpenViewer={setViewerTarget}
              />
            }
          />
          <Route
            path="/summaries"
            element={
              <SummaryWorkspacePage
                collections={collections}
                selectedCollectionId={selectedCollectionId}
                onSelectCollection={setSelectedCollectionId}
                onOpenViewer={setViewerTarget}
              />
            }
          />
          <Route
            path="/ask"
            element={<AskAIPage selectedCollectionId={selectedCollectionId} onOpenViewer={setViewerTarget} />}
          />
          <Route
            path="/contradictions"
            element={<ContradictionsPage selectedCollectionId={selectedCollectionId} onOpenViewer={setViewerTarget} />}
          />
          <Route
            path="/search"
            element={<SearchExplorerPage selectedCollectionId={selectedCollectionId} onOpenViewer={setViewerTarget} />}
          />
          <Route path="/evaluation" element={<EvaluationPage selectedCollectionId={selectedCollectionId} />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </Layout>
      <PdfViewerModal target={viewerTarget} onClose={() => setViewerTarget(null)} />
    </>
  );
};

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AppShell />
    </BrowserRouter>
  );
};

export default App;
