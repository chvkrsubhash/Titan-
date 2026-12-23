export function LoadingScreen({ label = "Opening workspace…" }: { label?: string }) {
  return (
    <main role="status" className="titan-loading">
      <img src="/titan.svg" alt="Titan" width="88" height="88" />
      <span>{label}</span>
    </main>
  );
}
