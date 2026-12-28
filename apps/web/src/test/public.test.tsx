import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { openRoute } from "./router";

describe("public pages", () => {
  it.each([
    ["/", "Apna Lekha Jokha: run your whole company from books that add up", "Run your whole company from books that add up."],
    ["/features", "Features | Apna Lekha Jokha", "The whole company, from first client to last rupee collected."],
    ["/security", "Security | Apna Lekha Jokha", "Your company's records should be correct and private."],
  ])("%s sets its own title and canonical link, and its headline reads as words", async (path, title, headline) => {
    await openRoute(path);
    expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent(headline);
    await waitFor(() => {
      expect(document.title).toBe(title);
    });
    expect(document.querySelector('link[rel="canonical"]')).toHaveAttribute("href", `https://apnalekhajokha.in${path}`);
  });
});
