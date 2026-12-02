import { useCallback, useState } from "react";
import ChatPreview from "../components/ChatPreview.jsx";
import Header from "../components/Header.jsx";
import RecentDocuments from "../components/RecentDocuments.jsx";
import Sidebar from "../components/Sidebar.jsx";
import UploadCard from "../components/UploadCard.jsx";

export default function DashboardPage() {
  const [activeNav, setActiveNav] = useState("dashboard");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [documents, setDocuments] = useState([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState("");

  const handleDocumentsLoaded = useCallback((loadedDocs) => {
    setDocuments(loadedDocs);
    setSelectedDocumentId((prevId) => {
      if (prevId && loadedDocs.some((doc) => doc.id === prevId && doc.status === "completed")) {
        return prevId;
      }
      const firstReady = loadedDocs.find((doc) => doc.status === "completed");
      return firstReady ? firstReady.id : "";
    });
  }, []);

  const showDocumentsSection = activeNav === "dashboard" || activeNav === "documents";
  const showChatSection = activeNav === "dashboard" || activeNav === "chat";

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <Sidebar
        activeNav={activeNav}
        onSelectNav={setActiveNav}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header onOpenMobile={() => setMobileOpen(true)} />

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto grid max-w-7xl grid-cols-1 gap-6 xl:grid-cols-12">
            {showDocumentsSection && (
              <div
                className={`space-y-6 ${
                  showChatSection ? "xl:col-span-7" : "xl:col-span-12"
                }`}
              >
                <UploadCard
                  onUploadSuccess={(uploadedDoc) => {
                    if (uploadedDoc?.id && uploadedDoc?.status === "completed") {
                      setSelectedDocumentId(uploadedDoc.id);
                    }
                    setRefreshKey((k) => k + 1);
                  }}
                />
                <RecentDocuments
                  refreshKey={refreshKey}
                  selectedDocumentId={selectedDocumentId}
                  onSelectDocument={setSelectedDocumentId}
                  onDocumentsLoaded={handleDocumentsLoaded}
                />
              </div>
            )}

            {showChatSection && (
              <div className={showDocumentsSection ? "xl:col-span-5" : "xl:col-span-12"}>
                <ChatPreview
                  documents={documents}
                  selectedDocumentId={selectedDocumentId}
                  onSelectDocument={setSelectedDocumentId}
                />
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
