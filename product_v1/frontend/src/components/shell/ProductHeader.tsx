import type { ReactNode } from "react";
import { Icon, Logo, type IconName } from "../icons";
import { useUser } from "../../features/auth/AuthGate";
import { effectiveAudience, setPreviewExternal, usePreviewExternal } from "../../features/auth/audience";

const products: { id: string; href: string; title: string; english: string; icon: IconName; internalOnly?: boolean }[] = [
  { id: "workbench", href: "/", title: "用户工作台", english: "Case Workbench", icon: "folder" },
  { id: "evaluation", href: "/evaluation.html", title: "评测台", english: "Evaluation Lab", icon: "evaluation", internalOnly: true },
  { id: "studio", href: "/studio.html", title: "合成生成台", english: "Data Studio", icon: "studio", internalOnly: true },
  { id: "review", href: "/review.html", title: "数据审核台", english: "Review Desk", icon: "review", internalOnly: true },
];
export function ProductHeader({ product, children, english = false }: { product: string; children?: ReactNode; english?: boolean }) {
  const user = useUser();
  const previewExternal = usePreviewExternal();
  const audience = effectiveAudience(user, previewExternal);
  const visible = products.filter(p => audience === "internal" || !p.internalOnly);
  return <header className="product-header">
    <a href="/" className="product-brand"><Logo /><span><strong>ScreenshotLegal</strong><small>{english ? "LEGAL INTELLIGENCE WORKSPACE" : "法律科技 · 电子证据工作空间"}</small></span></a>
    <div className="product-switcher" role="group" aria-label={english ? "Products" : "产品入口"}>{visible.map(p => <a key={p.id} href={p.href} aria-current={product === p.id ? "page" : undefined}><Icon name={p.icon} size={18} /><span>{english ? p.english : p.title}</span></a>)}</div>
    <div className="product-account">
      {user?.role === "admin" && <button type="button" className="preview-toggle" aria-pressed={previewExternal} onClick={() => setPreviewExternal(!previewExternal)}>{previewExternal ? (english ? "Exit external preview" : "退出外部视角预览") : (english ? "Preview as external user" : "以外部用户视角预览")}</button>}
      <a href="/?account=1">{english ? "Account & permissions" : "账号与权限"}</a>{children}
    </div>
  </header>;
}
