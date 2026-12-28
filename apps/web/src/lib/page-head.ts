const SITE = "https://apnalekhajokha.in";

/** Title, description and canonical link for a public page. Each page needs its own canonical, or search engines drop it as a copy of the home page. */
export function pageHead({ title, description, path }: { title: string; description: string; path: string }) {
  return {
    meta: [{ title }, { name: "description", content: description }],
    links: [{ rel: "canonical", href: `${SITE}${path}` }],
  };
}
