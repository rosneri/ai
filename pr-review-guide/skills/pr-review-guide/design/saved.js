// What the reader saves: marks, questions and the place. The list keeps it on disk, next to the
// guide. A guide opened straight from disk has no list, so there only this browser may keep it.
(() => {
  const prg = window.prg;
  const { store, say } = prg;
  const OWN = `prg-ask:${prg.page}`; // Questions from before 0.6.0, and of a guide opened from disk.
  const waitingRoom = prg.keeper(`prg-unsent:${prg.page}`);
  const BROUGHT = `prg-brought:${prg.page}`;
  const block = document.getElementById("prg-saved");
  const given = block ? JSON.parse(block.textContent) : null;

  function read(key) {
    try {
      const value = JSON.parse(store.get(key));
      return Array.isArray(value) ? value : [];
    } catch {
      return [];
    }
  }
  // Questions from before 0.5.0 have no id.
  const withId = (one) => ({
    ...one,
    id: one.id || [one.section, one.question, one.excerpt].join("\n").slice(0, 3000),
  });
  const own = () => read(OWN).map(withId);

  const nothing = { read: {}, closed: {}, questions: [], gone: [], place: "", note: "" };
  let state = given ? { ...nothing, ...given.saved } : { ...nothing, questions: own() };
  let version = given?.version;
  let unsent = given ? waitingRoom.take().flat() : [];
  let sending = false;
  let kept = true;
  let notBefore = 0; // After a change that could not be saved, the next try comes later.
  const keepUnsent = () => waitingRoom.set(unsent.length ? unsent : null);
  if (unsent.length) keepUnsent();

  // The same changes that reader.py makes on disk.
  function apply(to, step) {
    const at = (id) => to.questions.findIndex((one) => one.id === id);
    const marked = { read: to.read, close: to.closed }[step.do];
    if (marked) {
      for (const [id, mark] of Object.entries(step.items)) {
        const marks = (marked[id] || "").split(" ").filter((one) => one && one !== mark);
        marked[id] = [...marks, mark].slice(-5).join(" ");
      }
    } else if (step.do === "unread") for (const id of step.items) delete to.read[id];
    else if (step.do === "open") for (const id of Object.keys(step.items)) delete to.closed[id];
    else if (step.do === "note") to.note = step.note;
    else if (step.do === "delete") {
      to.questions = to.questions.filter((one) => one.id !== step.id);
      to.gone.push(step.id);
    } else if (step.do === "place") to.place = step.place;
    else if (step.do === "ask") {
      const index = at(step.question.id);
      if (index < 0) {
        const { id, question } = step.question;
        if (question && !to.gone.includes(id)) to.questions.push(step.question);
      } else to.questions[index] = { ...to.questions[index], ...step.question };
    } else if (step.do === "bring") {
      const fresh = step.questions.filter((one) => at(one.id) < 0 && !to.gone.includes(one.id));
      to.questions.push(...fresh);
    }
  }
  const tell = () => document.dispatchEvent(new CustomEvent("prg-saved"));

  function take(answer) {
    version = answer.version ?? version;
    if (!answer.saved) {
      say(answer.reason, { seen: true });
      return;
    }
    state = { ...nothing, ...answer.saved };
    for (const step of unsent) apply(state, step);
    tell();
  }

  // Changes wait here while the list is stopped, also after the page is closed.
  async function send() {
    if (sending || !unsent.length || Date.now() < notBefore) return;
    sending = true;
    const steps = [...unsent];
    const body = JSON.stringify(steps);
    try {
      const answer = await fetch(given.url, {
        method: "POST",
        headers: { "X-PRG-Open": "1" },
        body,
        keepalive: new Blob([body]).size < 60000, // Browsers refuse more than 64 KB.
      });
      if (!answer.ok) throw new Error(answer.statusText);
      const result = await answer.json();
      if (result.saved) {
        unsent = unsent.slice(steps.length);
        keepUnsent();
        if (steps.some((step) => step.do === "bring")) store.set(BROUGHT, "1");
      } else {
        // It stays in this browser until it can be saved.
        notBefore = Date.now() + 15000;
        result.reason += " This browser keeps it and tries again.";
      }
      take(result);
    } catch {
      // The list has stopped. The page says so, and this is sent when it is back.
    }
    sending = false;
  }

  function change(step) {
    if (given) {
      apply(state, step);
      unsent.push(step);
      keepUnsent();
      send();
    } else {
      // Another tab can hold the same guide, so every change starts from what is kept now.
      if (kept) state.questions = own();
      apply(state, step);
      const before = kept;
      kept = store.set(OWN, JSON.stringify(state.questions));
      if (before && !kept) {
        say("This browser does not keep questions for this page. Copy them before you close it.", {
          seen: true,
        });
      }
    }
    tell();
  }

  if (given) {
    if (given.reason) say(given.reason, { seen: true });
    for (const step of unsent) apply(state, step);
    if (own().length && !store.get(BROUGHT) && !unsent.some((step) => step.do === "bring")) {
      change({ do: "bring", questions: own() });
    }
    send();
    // live.js asks the list every second, and says what it saw.
    document.addEventListener("prg-now", ({ detail }) => {
      if (unsent.length) send();
      else if (detail !== version && !sending) {
        version = detail;
        fetch(given.url, { cache: "no-store" })
          .then((answer) => answer.json())
          .then(take, () => {});
      }
    });
  } else {
    addEventListener("storage", (event) => {
      if (event.key !== OWN) return;
      state.questions = own();
      tell();
    });
  }

  prg.saved = {
    onDisk: Boolean(given),
    change,
    state: () => state,
    read: () => state.read,
    questions: () => state.questions,
    place: () => state.place,
  };
})();
