export function Header() {
  return (
    <header className="site-header">
      <a className="brand" href="#top" aria-label="Company AI home">
        <span className="brand-mark" aria-hidden="true">
          CA
        </span>
        <span>Company AI</span>
      </a>
      <span className="header-status">Local POC</span>
    </header>
  );
}
