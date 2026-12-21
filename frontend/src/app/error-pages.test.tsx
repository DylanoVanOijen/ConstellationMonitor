import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import GlobalError from "./global-error";
import NotFound from "./not-found";

// The built-in Next.js 404 / global-error pages render inline style
// attributes and <style> elements, which `style-src 'self'` blocks.
function expectNoInlineStyles(html: string) {
  expect(html).not.toMatch(/\sstyle=/i);
  expect(html).not.toMatch(/<style[\s>]/i);
  expect(html).not.toMatch(/<script[\s>]/i);
  expect(html).not.toMatch(/\son[a-z]+=/i);
}

describe("CSP-compatible error pages", () => {
  it("not-found renders without inline styles or scripts", () => {
    const html = renderToStaticMarkup(<NotFound />);
    expect(html).toContain("Page not found");
    expect(html).toContain('href="/"');
    expectNoInlineStyles(html);
  });

  it("global-error renders without inline styles or scripts", () => {
    const html = renderToStaticMarkup(
      <GlobalError error={new Error("boom")} reset={() => {}} />,
    );
    expect(html).toContain("Something went wrong");
    expect(html).not.toContain("boom");
    expectNoInlineStyles(html);
  });
});
