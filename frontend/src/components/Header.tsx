interface HeaderProps {
  username?: string;
  onLogout?: () => void;
}

export function Header({ username, onLogout }: HeaderProps) {
  return (
    <header className="site-header">
      <a className="brand" href="#top" aria-label="Company AI home">
        <span className="brand-mark" aria-hidden="true">
          CA
        </span>
        <span>Company AI</span>
      </a>
      {username && onLogout ? (
        <div className="header-user">
          <span>{username}</span>
          <button className="header-logout" onClick={onLogout} type="button">
            Sign out
          </button>
        </div>
      ) : (
        <span className="header-status">Local POC</span>
      )}
    </header>
  );
}
