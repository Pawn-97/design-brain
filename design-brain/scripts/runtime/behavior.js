// A single scenario runs in a fresh browser page on synthetic data.
window.addEventListener("load", () => setTimeout(async () => {
  const spec = /*__CASE__*/null;
  const observations = [];
  const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
  const publish = error => {
    const result = document.createElement("pre");
    result.id = "db-render-result";
    result.textContent = JSON.stringify({observations, error, width: window.innerWidth, height: window.innerHeight});
    document.body.append(result);
  };
  try {
    const studio = window.DesignBrainStudio;
    const canvas = document.getElementById("product-canvas");
    if (!studio || !canvas) throw Error("Missing scenario controls");
    studio.setScenario(spec.scenario);
    studio.setState(spec.state);
    await pause(100);
    if (canvas.dataset.dbScenario !== spec.scenario || canvas.dataset.dbState !== spec.state) {
      throw Error("Scenario or state was not selected");
    }
    function target(id) {
      const hits = [...canvas.querySelectorAll("[data-db-id]")].filter(node =>
        node.dataset.dbId === id && node.checkVisibility({opacityProperty: true, visibilityProperty: true}) &&
        node.getClientRects().length);
      if (hits.length !== 1) throw Error("Expected one visible control: " + id);
      const node = hits[0];
      node.scrollIntoView({block: "center", inline: "center", behavior: "instant"});
      const box = node.getBoundingClientRect();
      const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
      if (!hit || !node.contains(hit)) throw Error("Covered control: " + id);
      return node;
    }
    let acted = false;
    for (const step of spec.steps) {
      const node = target(step.id);
      if ("expect" in step) {
        const actual = node.innerText.trim().replace(/\s+/g, " ").slice(0, 240);
        observations.push({control: step.id, expected: step.expect, actual});
        if (actual !== step.expect) throw Error("Expected " + step.expect + ", observed " + actual);
        continue;
      }
      if (node.matches(":disabled,[aria-disabled=true]")) throw Error("Disabled: " + step.id);
      if ("key" in step) {
        node.focus();
        if (document.activeElement !== node) throw Error("Cannot focus " + step.id);
        const init = {key: step.key, code: step.key === " " ? "Space" : step.key, bubbles: true, cancelable: true};
        node.dispatchEvent(new KeyboardEvent("keydown", init));
        (document.activeElement || node).dispatchEvent(new KeyboardEvent("keyup", init));
      } else if ("fill" in step) {
        node.value = step.fill;
        node.dispatchEvent(new Event("input", {bubbles: true}));
        node.dispatchEvent(new Event("change", {bubbles: true}));
      } else {
        node.click();
      }
      acted = true;
      await pause(150);
    }
    if ((!acted && spec.display !== true) || !observations.length) throw Error("Missing action or outcome");
    publish("");
  } catch (e) {
    publish(String(e.message || e).slice(0, 400));
  }
}, 100));
