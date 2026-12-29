import { api } from "./api.js";
import { el, pageHead, problemAlert, replace } from "./ui.js";
import { render as renderEvents } from "./pages/events.js";
import { render as renderEventDetail } from "./pages/event_detail.js";
import { render as renderEventApply } from "./pages/event_apply.js";
import { render as renderApplications } from "./pages/applications.js";
import { render as renderApplicationDetail } from "./pages/application_detail.js";
import { render as renderReports } from "./pages/reports.js";
import { render as renderNotifications } from "./pages/notifications.js";
import { render as renderWebhooks } from "./pages/webhooks.js";

const userNode = document.getElementById("workflow-user");
const currentUser = JSON.parse(userNode ? userNode.textContent : "{}");
const appContainer = document.getElementById("app");
const routeAnnouncer = document.getElementById("route-announcer");

let currentController = null;
let renderSequence = 0;
let previousPath = null;
let unauthorizedRedirecting = false;

function exact(...paths) {
    return (path) => (paths.includes(path) ? {} : null);
}

function idRoute(prefix, suffix = "") {
    const pattern = new RegExp(`^${prefix}/(\\d+)${suffix}$`);
    return (path) => {
        const match = path.match(pattern);
        return match ? { id: match[1] } : null;
    };
}

const routes = [
    { match: exact("/", "/events"), nav: "events", page: renderEvents },
    { match: idRoute("/events", "/apply"), nav: "events", page: renderEventApply },
    { match: idRoute("/events"), nav: "events", page: renderEventDetail },
    { match: exact("/applications"), nav: "applications", page: renderApplications },
    {
        match: idRoute("/applications"),
        nav: "applications",
        page: renderApplicationDetail,
    },
    { match: exact("/reports"), nav: "reports", page: renderReports, proOnly: true },
    { match: exact("/notifications"), nav: "notifications", page: renderNotifications },
    { match: exact("/webhooks"), nav: "webhooks", page: renderWebhooks, proOnly: true },
];

function normalizePath(pathname) {
    let relative = pathname;
    if (relative.startsWith("/workflow")) {
        relative = relative.slice("/workflow".length);
    }
    if (!relative) relative = "/";
    if (relative.length > 1 && relative.endsWith("/")) {
        relative = relative.slice(0, -1);
    }
    return relative;
}

function parseLocation() {
    const path = normalizePath(window.location.pathname);
    const query = {};
    const params = new URLSearchParams(window.location.search);
    for (const [key, value] of params.entries()) {
        if (value !== "") query[key] = value;
    }
    return { path, query };
}

function setupNavigationVisibility() {
    document.querySelectorAll("[data-requires-pro]").forEach((node) => {
        node.hidden = !currentUser.is_pro;
    });
}

function updateActiveNav(navKey) {
    document.querySelectorAll("[data-nav]").forEach((link) => {
        if (link.dataset.nav === navKey) {
            link.setAttribute("aria-current", "page");
        } else {
            link.removeAttribute("aria-current");
        }
    });
}

async function refreshUnread() {
    try {
        const data = await api.get("/notifications/?unread=true&page_size=1");
        const badge = document.getElementById("unread-badge");
        const countNode = document.getElementById("unread-count");
        if (!badge || !countNode) return;
        const count = Number(data?.count || 0);
        if (count > 0) {
            countNode.textContent = count > 99 ? "99+" : String(count);
            badge.hidden = false;
        } else {
            badge.hidden = true;
        }
    } catch (error) {
        if (error?.status !== 401) {
            console.warn("Не удалось обновить счётчик уведомлений", error);
        }
    }
}

function renderDenied(container, title, description) {
    replace(
        container,
        pageHead({ title, description }),
        el(
            "div",
            { class: "card" },
            el(
                "p",
                { class: "muted" },
                "Если доступ нужен по работе, обратитесь к организатору мероприятия или администратору."
            ),
            el(
                "a",
                { class: "btn btn--primary", href: "/workflow/events", "data-link": true },
                "К мероприятиям"
            )
        )
    );
}

function renderNotFound(container) {
    replace(
        container,
        pageHead({
            title: "Страница не найдена",
            description: "Проверьте адрес или вернитесь к списку мероприятий.",
        }),
        el(
            "div",
            { class: "card" },
            el("p", {}, "Такого раздела в интерфейсе автоматизации нет."),
            el(
                "a",
                { class: "btn btn--primary", href: "/workflow/events", "data-link": true },
                "К мероприятиям"
            )
        )
    );
}

async function renderRoute({ focus = false } = {}) {
    const { path, query } = parseLocation();
    const sequence = ++renderSequence;
    if (currentController) currentController.abort();
    const controller = new AbortController();
    currentController = controller;

    document.querySelectorAll("dialog[open]").forEach((dialog) => dialog.close());

    let matched = null;
    let matchedParams = null;
    for (const candidate of routes) {
        const params = candidate.match(path);
        if (params) {
            matched = candidate;
            matchedParams = params;
            break;
        }
    }

    setupNavigationVisibility();
    updateActiveNav(matched?.nav || null);

    if (matched?.proOnly && !currentUser.is_pro) {
        appContainer.setAttribute("aria-busy", "false");
        renderDenied(
            appContainer,
            "Недостаточно прав",
            "Раздел доступен пользователям с ролью организатора (pro_user) или суперпользователя."
        );
        if (routeAnnouncer) routeAnnouncer.textContent = "Недостаточно прав";
        return;
    }

    const navigate = (url, options = {}) => {
        if (options.replace) {
            window.history.replaceState({}, "", url);
        } else {
            window.history.pushState({}, "", url);
        }
        renderRoute({ focus: true });
    };

    const context = {
        path,
        query,
        params: matchedParams || {},
        user: currentUser,
        signal: controller.signal,
        navigate,
        refreshUnread,
    };

    try {
        if (!matched) {
            appContainer.setAttribute("aria-busy", "false");
            renderNotFound(appContainer);
        } else {
            await matched.page(appContainer, context);
        }
        if (sequence !== renderSequence) return;
        appContainer.setAttribute("aria-busy", "false");
        const title = appContainer.querySelector("h1")?.textContent;
        document.title = title ? `${title} · MC IKIT` : "Автоматизация мероприятий · MC IKIT";
        if (routeAnnouncer) {
            routeAnnouncer.textContent = title || "Страница загружена";
        }
        if (focus || (previousPath !== null && previousPath !== path)) {
            const heading = appContainer.querySelector("h1");
            if (heading) {
                if (!heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
                heading.focus({ preventScroll: true });
            }
        }
        refreshUnread();
    } catch (error) {
        if (error?.name === "AbortError" || sequence !== renderSequence) return;
        appContainer.setAttribute("aria-busy", "false");
        if (error?.status === 401) {
            window.dispatchEvent(new CustomEvent("workflow:unauthorized"));
            return;
        }
        replace(
            appContainer,
            pageHead({ title: "Ошибка загрузки" }),
            problemAlert(error, "Не удалось загрузить раздел"),
            el(
                "button",
                {
                    type: "button",
                    class: "btn btn--primary",
                    style: { marginTop: "1rem" },
                    onclick: () => renderRoute({ focus: true }),
                },
                "Повторить"
            )
        );
    }

    if (sequence === renderSequence) {
        previousPath = path;
    }
}

document.addEventListener("click", (event) => {
    if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
    ) {
        return;
    }
    const anchor = event.target.closest("a[data-link]");
    if (!anchor) return;
    const url = new URL(anchor.href, window.location.origin);
    if (url.origin !== window.location.origin) return;
    if (!url.pathname.startsWith("/workflow")) return;
    event.preventDefault();
    window.history.pushState({}, "", url.pathname + url.search + url.hash);
    renderRoute({ focus: true });
});

window.addEventListener("popstate", () => renderRoute({ focus: false }));

window.addEventListener("workflow:unauthorized", () => {
    if (unauthorizedRedirecting) return;
    unauthorizedRedirecting = true;
    const next = encodeURIComponent(window.location.pathname + window.location.search);
    const loginUrl = document.body.dataset.loginUrl || "/users/login/";
    window.location.assign(`${loginUrl}?next=${next}`);
});

setupNavigationVisibility();
renderRoute();
