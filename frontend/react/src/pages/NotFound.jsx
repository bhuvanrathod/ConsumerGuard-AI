import { Link } from "react-router-dom";

import { useTitle } from "../components/ui.jsx";

export default function NotFound() {
  useTitle("Page not found");
  return (
    <div className="container narrow section not-found">
      <p className="eyebrow">Error 404</p>
      <h1>Page not found</h1>
      <p>The page you asked for does not exist.</p>
      <Link className="btn btn-primary" to="/">Go to the home page</Link>
    </div>
  );
}
