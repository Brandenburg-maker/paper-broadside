// Keep registry searches in ?q=…&f8=… so links from other pages still work.
// The home overlay owns only the fragment. A search inside a group belongs
// to that detail entry and must never narrow its parent atlas.
const views = ["shape", "topics", "titles", "list"];
export type JourneyView = { step: number; recordId?: string; within?: string };

export function routes(library: boolean) {
  function readRoute() {
    const [path, search] = location.hash.split("?");
    const [root, mode, part, view] = path.split("/");
    const fallback = library
      ? { mode: "fields", key: "", step: 0, query: location.search.slice(1), within: "" }
      : undefined;
    if (root !== "#swarm" || !["fields", "arxiv", "cases", ...(library ? ["list"] : [])].includes(mode))
      return fallback;
    try {
      const key = part ? decodeURIComponent(part) : "";
      const params = new URLSearchParams(search);
      const within = params.get("within") ?? "";
      params.delete("within");
      return {
        // Older shared links used /fields/cs.RO for the arXiv atlas.
        mode: mode === "fields" && part && (part.includes(".") || part === "other") ? "arxiv" : mode,
        query: library ? location.search.slice(1) : params.toString(),
        key: mode === "cases" && key === "评测口径" ? "评测与结论" : key,
        step: Math.max(0, views.indexOf(view)),
        within,
        recordId: view === "list" ? history.state?.swarmRecord : undefined,
      };
    } catch {
      return fallback;
    }
  }

  function path(mode: string, key = "", step = 0, query = readRoute()?.query, within = "") {
    const prefix = library ? location.pathname + (query ? "?" + query : "") : "";
    if (library && mode === "fields" && !key) return prefix;
    const params = new URLSearchParams(library ? "" : query);
    if (within) params.set("within", within);
    return prefix + "#swarm/" + mode
      + (key ? "/" + encodeURIComponent(key) + "/" + views[step] : "")
      + (params.size ? "?" + params : "");
  }

  function pushView(mode: string, key = "") {
    const depth = key ? (history.state?.swarmDepth ?? 0) + 1 : 1;
    history.pushState({ ...history.state, swarmDepth: depth, swarmChild: !!key }, "", path(mode, key));
  }

  function replaceView(mode: string, key = "", step = 0, recordId?: string, query?: string, within?: string) {
    const url = path(mode, key, step, query, within);
    if ((library ? location.pathname + location.search + location.hash : location.hash) !== url
        || history.state?.swarmRecord !== recordId)
      history.replaceState({ ...history.state, swarmRecord: recordId }, "", url);
  }

  function leaveView(home: boolean) {
    const route = readRoute();
    if (!route) return;
    const depth = history.state?.swarmDepth ?? 0;
    if (home && depth) history.go(-depth);
    else if (!home && history.state?.swarmChild) history.back();
    else if (!home) replaceView(route.mode);
    else history.replaceState(history.state, "", location.pathname + location.search);
  }

  return { readRoute, pushView, replaceView, leaveView };
}
