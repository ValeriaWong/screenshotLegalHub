import React from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nProvider, useI18n } from "./i18n";
import { AuthGate, useUser } from "./features/auth/AuthGate";
import { effectiveAudience, usePreviewExternal } from "./features/auth/audience";
import { ResearchApp } from "./features/research/ResearchApp";
import { FeatureBoundary, Feedback } from "./components/feedback";
import "./design-system/tokens.css";
import "./styles/app.css";
import "./styles/research.css";
import "./styles/pack3.css";
document.documentElement.dataset.workbenchTheme = "pack3";
const client = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 1000 } } });
const product = location.pathname.includes("studio") ? "studio" : location.pathname.includes("review") ? "review" : "evaluation";

// Internal tools do not exist for external accounts: same not-found state
// the backend returns for their APIs, with a way back to the workbench.
function InternalOnly() {
  const { t } = useI18n();
  const user = useUser();
  const previewExternal = usePreviewExternal();
  if (effectiveAudience(user, previewExternal) === "external") {
    return <main className="account-settings-page"><Feedback state="empty" /><p>{t("pageNotFound")}</p><p><a href="/">{t("backToWorkbench")}</a></p></main>;
  }
  return <ResearchApp product={product} />;
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode><QueryClientProvider client={client}><I18nProvider><AuthGate><FeatureBoundary label="页面加载失败"><InternalOnly /></FeatureBoundary></AuthGate></I18nProvider></QueryClientProvider></React.StrictMode>,
);
