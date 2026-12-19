/* شاشة المهام: بترسم اللي راجع من /api/tasks.
   المنطق في tasks.js (بيتختبر بـnode)، والرسم هنا. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.KemetTasksView = factory(root.KemetTasks);
})(typeof self !== "undefined" ? self : this, function (Tasks) {
  "use strict";

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function render(container, payload, handlers) {
    var api = handlers || {};
    container.textContent = "";
    var counts = Tasks.counts(payload);
    var total = Tasks.hasAny(payload);
    var tab = api.tab === "all" ? "all" : "groups";

    var header = el("header", "tasks-head");
    header.appendChild(el("h1", "tasks-title", "المهام"));
    var chips = el("div", "tasks-chips");
    [["today", "النهاردة"], ["week", "الأسبوع"], ["no_due", "بلا وقت"]].forEach(function (pair) {
      var chip = el("span", "tasks-chip" + (counts[pair[0]] ? "" : " is-zero"));
      chip.appendChild(el("b", null, String(counts[pair[0]])));
      chip.appendChild(el("span", null, pair[1]));
      chips.appendChild(chip);
    });
    header.appendChild(chips);
    // تابين: المجموعات (الافتراضي) و«كل المهام» كقايمة واحدة.
    var tabs = el("div", "tasks-tabs");
    [["groups", "المجموعات"], ["all", "كل المهام"]].forEach(function (pair) {
      var button = el("button", "tasks-tab" + (tab === pair[0] ? " is-active" : ""), pair[1]);
      button.type = "button";
      button.setAttribute("role", "tab");
      button.setAttribute("aria-selected", tab === pair[0] ? "true" : "false");
      button.addEventListener("click", function () {
        if (api.onTab) api.onTab(pair[0]);
      });
      tabs.appendChild(button);
    });
    header.appendChild(tabs);
    container.appendChild(header);

    if (!total) {
      var empty = el("div", "tasks-empty");
      empty.appendChild(el("p", "tasks-empty-title", "مفيش مهام دلوقتي"));
      empty.appendChild(el("p", "tasks-empty-hint", "أي مهمة تكتبها في الشات هتظهر هنا."));
      container.appendChild(empty);
      return;
    }

    if (tab === "all") {
      var flat = el("section", "tasks-group");
      var flatHead = el("div", "tasks-group-head");
      flatHead.appendChild(el("h2", "tasks-group-label", "كل المهام"));
      flatHead.appendChild(el("span", "tasks-group-count", String((payload.groups.all || []).length)));
      flat.appendChild(flatHead);
      (payload.groups.all || []).forEach(function (task) {
        flat.appendChild(row(task, api));
      });
      container.appendChild(flat);
      return;
    }

    Tasks.sections(payload).forEach(function (section) {
      if (section.key === "all") return; // «كل المهام» تاب تاني، مش قسم جنب التلاتة
      var block = el("section", "tasks-group");
      var head = el("div", "tasks-group-head");
      head.appendChild(el("h2", "tasks-group-label", section.label));
      head.appendChild(el("span", "tasks-group-count", String(section.items.length)));
      block.appendChild(head);
      section.items.forEach(function (task) {
        block.appendChild(row(task, api));
      });
      container.appendChild(block);
    });
  }

  function row(task, api) {
    var item = el("article", "task" + (task.status === "done" ? " is-done" : ""));
    var main = el("div", "task-main");
    main.appendChild(el("p", "task-title", task.title || "من غير عنوان"));
    var meta = el("div", "task-meta");
    meta.appendChild(el("span", "task-time", Tasks.timeLabel(task.due_at)));
    meta.appendChild(el("span", "task-status", Tasks.statusLabel(task.status)));
    main.appendChild(meta);
    item.appendChild(main);

    var actions = Tasks.actions(task.status);
    if (actions.length) {
      var buttons = el("div", "task-actions");
      actions.slice(0, 1).forEach(function (action) {
        // لمهمة خلصت، الزر بيرجّعها — الكلمة «ابدأ» مش مفهومة هنا.
        var label = task.status === "done" ? "رجّعها" : action.label;
        var button = el("button", "task-action", label);
        button.type = "button";
        button.addEventListener("click", function () {
          if (api.onStatus) api.onStatus(task, action.status);
        });
        buttons.appendChild(button);
      });
      item.appendChild(buttons);
    }
    return item;
  }

  return { render: render };
});
