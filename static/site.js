// Only adds to finished pages: without this file the list is complete and a screenshot is a plain link
document.addEventListener("DOMContentLoaded", () => {
	const table = document.querySelector(".list");
	if (table) setUpList(table);

	const shots = [...document.querySelectorAll(".shots a")];
	if (shots.length && window.HTMLDialogElement) setUpViewer(shots);
});

const PER_PAGE = 10;

const byName = (a, b) => a.name.localeCompare(b.name, "en");
// Dates are in ISO 8601 and in UTC, so they can be compared as text
const byText = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
const ORDERS = {
	updated: (a, b) => byText(b.updated, a.updated) || byName(a, b),
	newest: (a, b) => byText(b.created, a.created) || byName(a, b),
	oldest: (a, b) => byText(a.created, b.created) || byName(a, b),
	name: byName,
	downloads: (a, b) => b.downloads - a.downloads || byName(a, b),
};

function setUpList(table) {
	const tools = document.querySelector(".tools");
	const search = tools.elements.q;
	const sort = tools.elements.sort;
	const status = document.querySelector(".status");
	const none = document.querySelector(".none");
	const pager = document.querySelector(".pages");
	const plugins = [...table.tBodies[0].rows].map((row) => ({
		row,
		name: row.querySelector("a").textContent,
		text: `${row.cells[0].textContent} ${row.dataset.names}`.toLowerCase(),
		updated: row.dataset.updated,
		created: row.dataset.created,
		downloads: Number(row.dataset.downloads),
	}));

	let state = parse(location.search);
	// Letters typed in a row are one step for the Back button
	let typing = false;

	function parse(query) {
		const params = new URLSearchParams(query);
		const order = params.get("sort");
		return {
			q: (params.get("q") || "").trim(),
			sort: Object.keys(ORDERS).includes(order) ? order : "updated",
			page: Math.max(1, parseInt(params.get("page"), 10) || 1),
		};
	}

	function address({ q, sort, page }) {
		const params = new URLSearchParams();
		if (q) params.set("q", q);
		if (sort !== "updated") params.set("sort", sort);
		if (page > 1) params.set("page", page);
		return location.pathname + (params.toString() && `?${params}`);
	}

	function show() {
		const words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
		const found = plugins.filter(({ text }) => words.every((word) => text.includes(word))).sort(ORDERS[state.sort]);
		const pages = Math.max(1, Math.ceil(found.length / PER_PAGE));
		state.page = Math.min(state.page, pages);
		const first = (state.page - 1) * PER_PAGE;

		table.tBodies[0].replaceChildren(...found.slice(first, first + PER_PAGE).map(({ row }) => row));
		table.hidden = !found.length;
		none.hidden = found.length > 0;
		none.querySelector("b").textContent = state.q;
		// A space at the end of the typed text must survive
		if (search.value.trim() !== state.q) search.value = state.q;
		sort.value = state.sort;
		showPages(pages);

		const count = found.length === 1 ? "1 plugin" : `${found.length || "No"} plugins`;
		status.textContent = `${count} found${pages > 1 ? `, page ${state.page} of ${pages}` : ""}`;
	}

	function showPages(pages) {
		const link = (page, text) => {
			const item = document.createElement(page < 1 || page > pages ? "span" : "a");
			if (item.matches("a")) item.href = address({ ...state, page });
			item.textContent = text;
			return item;
		};
		const numbers = Array.from({ length: pages }, (_, i) => link(i + 1, i + 1));
		numbers[state.page - 1].setAttribute("aria-current", "page");
		pager.replaceChildren(link(state.page - 1, "Previous"), ...numbers, link(state.page + 1, "Next"));
		pager.hidden = pages < 2;
	}

	function go(change, replace = false) {
		state = { ...state, page: 1, ...change };
		show();
		if (address(state) !== location.pathname + location.search) {
			history[replace ? "replaceState" : "pushState"](null, "", address(state));
		}
	}

	search.addEventListener("input", () => {
		const q = search.value.trim();
		if (q === state.q) return;
		go({ q }, typing);
		typing = true;
	});
	search.addEventListener("change", () => { typing = false; });
	sort.addEventListener("change", () => go({ sort: sort.value }));
	tools.addEventListener("submit", (event) => event.preventDefault());

	none.querySelector("button").addEventListener("click", () => {
		go({ q: "" });
		search.focus();
	});

	pager.addEventListener("click", (event) => {
		const link = event.target.closest("a");
		if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
		event.preventDefault();
		go(parse(link.search));
		tools.scrollIntoView();
		// The link that was used is gone, the keyboard goes on from the top of the list
		table.focus({ preventScroll: true });
	});

	window.addEventListener("popstate", () => {
		typing = false;
		state = parse(location.search);
		show();
	});

	show();
	tools.hidden = false;
}

function setUpViewer(links) {
	const viewer = document.createElement("dialog");
	viewer.className = "viewer";
	viewer.setAttribute("aria-label", "Screenshots");
	viewer.innerHTML = `
<button type="button" class="close" aria-label="Close">&#10005;</button>
<button type="button" class="previous" aria-label="Previous screenshot">&#8249;</button>
<figure><img alt=""><figcaption aria-live="polite"><span></span> <span class="dim"></span></figcaption></figure>
<button type="button" class="next" aria-label="Next screenshot">&#8250;</button>`;
	document.body.append(viewer);

	const picture = viewer.querySelector("img");
	const [caption, position] = viewer.querySelectorAll("figcaption span");
	const alone = links.length < 2;
	viewer.querySelector(".previous").hidden = alone;
	viewer.querySelector(".next").hidden = alone;
	let current = 0;
	let opened;

	function show(index) {
		current = (index + links.length) % links.length;
		const { src, alt } = links[current].querySelector("img");
		picture.src = src;
		picture.alt = alt;
		caption.textContent = alt;
		position.textContent = alone ? "" : `${current + 1} / ${links.length}`;
	}

	picture.addEventListener("load", () => {
		// Small pictures grow too, but not until they are blurred
		picture.style.setProperty("--width", `${picture.naturalWidth * 1.5}px`);
		picture.style.setProperty("--ratio", picture.naturalWidth / picture.naturalHeight);
	});

	links.forEach((link, index) => link.addEventListener("click", (event) => {
		if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
		event.preventDefault();
		opened = link;
		show(index);
		viewer.showModal();
	}));

	viewer.addEventListener("click", ({ target }) => {
		if (target.closest(".previous")) show(current - 1);
		else if (target.closest(".next")) show(current + 1);
		else if (!target.closest("img, figcaption")) viewer.close();
	});
	viewer.addEventListener("keydown", ({ key }) => {
		if (key === "ArrowLeft") show(current - 1);
		if (key === "ArrowRight") show(current + 1);
	});
	// Safari does not focus a clicked link, so the browser would not return there by itself
	viewer.addEventListener("close", () => opened.focus());

	let start = null;
	viewer.addEventListener("touchstart", ({ touches }) => {
		// Two fingers zoom, and one finger moves a zoomed picture
		const zoomed = window.visualViewport && visualViewport.scale > 1.01;
		start = touches.length === 1 && !zoomed ? touches[0] : null;
	}, { passive: true });
	viewer.addEventListener("touchend", ({ changedTouches: [end] }) => {
		if (!start) return;
		const x = end.clientX - start.clientX;
		const y = end.clientY - start.clientY;
		start = null;
		if (Math.abs(x) > 40 && Math.abs(x) > Math.abs(y) * 1.5) show(current + (x < 0 ? 1 : -1));
	});
}
