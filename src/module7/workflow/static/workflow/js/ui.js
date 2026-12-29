let uidCounter = 0;

export function nextId(prefix = "wf") {
    uidCounter += 1;
    return `${prefix}-${uidCounter}`;
}

export function append(node, children) {
    for (const child of Array.isArray(children) ? children.flat(Infinity) : [children]) {
        if (child === null || child === undefined || child === false) continue;
        if (child instanceof Node) {
            node.append(child);
        } else if (Array.isArray(child)) {
            append(node, child);
        } else {
            node.append(document.createTextNode(String(child)));
        }
    }
    return node;
}

export function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
        if (value === null || value === undefined || value === false) continue;
        if (key === "class") node.className = value;
        else if (key === "dataset") Object.assign(node.dataset, value);
        else if (key === "style" && typeof value === "object") Object.assign(node.style, value);
        else if (key.startsWith("on") && typeof value === "function") {
            node.addEventListener(key.slice(2).toLowerCase(), value);
        } else if (value === true) {
            node.setAttribute(key, "");
        } else {
            node.setAttribute(key, String(value));
        }
    }
    append(node, children);
    return node;
}

export function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
    return node;
}

export function replace(node, ...children) {
    clear(node);
    append(node, children);
    return node;
}

export function spinner() {
    return el("span", { class: "spinner", "aria-hidden": "true" });
}

export function renderLoading(container, text = "Загрузка…") {
    container.setAttribute("aria-busy", "true");
    return replace(
        container,
        el("div", { class: "page-loading", role: "status" }, spinner(), el("span", {}, text))
    );
}

export function setButtonLoading(button, loading, label = "Подождите…") {
    if (!button) return;
    if (loading) {
        if (!button._originalChildren) {
            button._originalChildren = Array.from(button.childNodes);
        }
        button.disabled = true;
        button.setAttribute("aria-busy", "true");
        replace(button, spinner(), el("span", {}, label));
    } else {
        button.disabled = false;
        button.removeAttribute("aria-busy");
        if (button._originalChildren) {
            replace(button, button._originalChildren);
            button._originalChildren = null;
        }
    }
}

export const STATUS_LABELS = {
    pending: "На согласовании",
    approved: "Одобрена",
    rejected: "Отклонена",
    cancelled: "Отозвана",
};

export const STATUS_ORDER = ["pending", "approved", "rejected", "cancelled"];

export function statusLabel(status) {
    return STATUS_LABELS[status] || status || "—";
}

export function statusBadge(status) {
    return el(
        "span",
        { class: `badge badge--${status || "neutral"}` },
        statusLabel(status)
    );
}

export const ROLE_LABELS = {
    user: "Участник",
    pro_user: "Организатор",
    super_user: "Суперпользователь",
};

export function roleLabel(role) {
    return ROLE_LABELS[role] || role || "—";
}

export function userLabel(user) {
    if (!user) return "—";
    const details = user.group || user.username;
    return details ? `${user.name} (${details})` : user.name;
}

export const WEBHOOK_EVENT_LABELS = {
    "application.created": "Заявка создана",
    "application.approved": "Заявка одобрена",
    "application.rejected": "Заявка отклонена",
    "application.cancelled": "Заявка отозвана",
};

export const FIELD_LABELS = {
    event: "Мероприятие",
    motivation: "Мотивация",
    assignee: "Исполнитель",
    comment: "Комментарий",
    scope: "Область списка",
    status: "Статус",
    date_from: "Дата начала",
    date_to: "Дата окончания",
    unread: "Фильтр непрочитанных",
    page_size: "Размер страницы",
    page: "Страница",
    url: "URL",
    description: "Описание",
    events: "События",
    is_active: "Активность",
    detail: "Запрос",
    non_field_errors: "Форма",
};

export function fieldLabel(field) {
    return FIELD_LABELS[field] || field;
}

export function describeProblems(error) {
    if (!error) return [];
    const lines = [];
    const detail = error.detail || error.message;
    if (detail) lines.push(detail);
    for (const item of error.fieldErrors ? error.fieldErrors() : []) {
        const prefix = fieldLabel(item.field);
        const text = `${prefix}: ${item.message}`;
        if (!lines.includes(text) && item.message !== detail) lines.push(text);
    }
    return lines;
}

export function problemAlert(error, heading = "Не удалось выполнить действие") {
    const lines = describeProblems(error);
    return el(
        "div",
        { class: "alert alert--error", role: "alert" },
        el(
            "div",
            {},
            el("strong", {}, heading),
            lines.length
                ? el(
                      "ul",
                      {},
                      ...lines.map((line) => el("li", {}, line))
                  )
                : el("div", {}, "Произошла неизвестная ошибка.")
        )
    );
}

export function toast(message, type = "success", duration = 4500) {
    const region = document.getElementById("toast-region");
    if (!region) return;
    const node = el(
        "div",
        { class: `toast toast--${type}` },
        el("span", {}, message),
        el(
            "button",
            {
                type: "button",
                "aria-label": "Закрыть уведомление",
                onclick: () => node.remove(),
            },
            el("span", { "aria-hidden": "true" }, "×")
        )
    );
    region.append(node);
    if (duration > 0) {
        window.setTimeout(() => {
            if (node.isConnected) node.remove();
        }, duration);
    }
}

export function confirmDialog({
    title,
    message,
    confirmLabel = "Подтвердить",
    cancelLabel = "Отмена",
    danger = false,
}) {
    return new Promise((resolve) => {
        const titleId = nextId("dialog-title");
        const dialog = el("dialog", { class: "confirm-dialog", "aria-labelledby": titleId });
        if (typeof dialog.showModal !== "function") {
            resolve(window.confirm(`${title}\n\n${message}`));
            return;
        }
        let settled = false;
        const finish = (result) => {
            if (settled) return;
            settled = true;
            resolve(result);
            if (dialog.open) dialog.close();
            dialog.remove();
        };
        const cancelButton = el(
            "button",
            { type: "button", class: "btn btn--secondary", onclick: () => finish(false) },
            cancelLabel
        );
        const confirmButton = el(
            "button",
            {
                type: "button",
                class: `btn ${danger ? "btn--danger" : "btn--primary"}`,
                onclick: () => finish(true),
            },
            confirmLabel
        );
        append(
            dialog,
            el(
                "div",
                { class: "confirm-dialog__body" },
                el("h2", { id: titleId }, title),
                el("p", {}, message),
                el("div", { class: "confirm-dialog__actions" }, cancelButton, confirmButton)
            )
        );
        dialog.addEventListener("cancel", (event) => {
            event.preventDefault();
            finish(false);
        });
        dialog.addEventListener("click", (event) => {
            if (event.target === dialog) finish(false);
        });
        document.getElementById("dialog-root").append(dialog);
        dialog.showModal();
        cancelButton.focus();
    });
}

export function formatDateTime(value) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return new Intl.DateTimeFormat("ru-RU", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
    }).format(date);
}

export function formatDateOnly(value) {
    if (!value) return "—";
    const [year, month, day] = String(value).split("-").map(Number);
    if (!year || !month || !day) return String(value);
    return new Intl.DateTimeFormat("ru-RU", {
        day: "numeric",
        month: "long",
        year: "numeric",
    }).format(new Date(year, month - 1, day));
}

export function formatEventDate(event) {
    const date = formatDateOnly(event.date);
    const time = event.time ? String(event.time).slice(0, 5) : "";
    return time ? `${date}, ${time}` : date;
}

const ART_EMOJIS = ["🎓", "💡", "🏆", "📅", "🚀", "🎯"];

export function eventArt(event, variant = "card") {
    const className = variant === "detail" ? "art art--detail" : "art";
    if (event.photo) {
        return el(
            "div",
            { class: className },
            el("img", {
                src: event.photo,
                alt: `Афиша мероприятия «${event.title}»`,
                loading: variant === "detail" ? null : "lazy",
            })
        );
    }
    const index = Math.abs(Number(event.id) || 0) % ART_EMOJIS.length;
    return el("div", { class: className, "aria-hidden": "true" }, ART_EMOJIS[index]);
}

export function registrationState(event) {
    if (event.registration_closed) {
        return {
            open: false,
            reason: "closed",
            label: "Регистрация закрыта",
            badgeClass: "badge--cancelled",
        };
    }
    const registered = Number(event.registered_count || 0);
    const limit = Number(event.max_members || 0);
    if (limit > 0 && registered >= limit) {
        return {
            open: false,
            reason: "full",
            label: "Мест нет",
            badgeClass: "badge--cancelled",
        };
    }
    return {
        open: true,
        reason: "",
        label: "Регистрация открыта",
        badgeClass: "badge--approved",
    };
}

export function eventCapacity(event) {
    const registered = Number(event.registered_count || 0);
    if (event.max_members) {
        return `${registered} из ${event.max_members} участников`;
    }
    return `${registered} участников · без ограничения`;
}

export function backLink(href, label) {
    return el("a", { href, class: "back-link", "data-link": true }, label);
}

export function breadcrumbs(items) {
    const list = [];
    items.forEach((item, index) => {
        if (index > 0) list.push(el("span", { "aria-hidden": "true" }, "/"));
        if (item.href) {
            list.push(
                el(
                    "a",
                    { href: item.href, "data-link": true },
                    item.label
                )
            );
        } else {
            list.push(el("span", { "aria-current": "page" }, item.label));
        }
    });
    return el("nav", { class: "breadcrumbs", "aria-label": "Хлебные крошки" }, list);
}

export function pageHead({ title, description, actions = null }) {
    return el(
        "div",
        { class: "page-head" },
        el(
            "div",
            {},
            el("h1", { id: "page-title", tabindex: "-1" }, title),
            description ? el("p", {}, description) : null
        ),
        actions ? el("div", { class: "cluster" }, actions) : null
    );
}

export function formField({ id, label, control, hint = "", error = "", required = false }) {
    const describedBy = (control.getAttribute("aria-describedby") || "")
        .split(/\s+/)
        .filter(Boolean);
    if (hint) describedBy.push(`${id}-hint`);
    if (error) describedBy.push(`${id}-error`);
    if (describedBy.length) {
        control.setAttribute(
            "aria-describedby",
            Array.from(new Set(describedBy)).join(" ")
        );
    }
    if (error) {
        control.setAttribute("aria-invalid", "true");
    }
    return el(
        "div",
        { class: "field" },
        el("label", { for: id }, label, required ? el("span", { class: "muted" }, " *") : null),
        control,
        hint ? el("div", { class: "hint", id: `${id}-hint` }, hint) : null,
        error
            ? el("div", { class: "field-error", id: `${id}-error`, role: "alert" }, error)
            : null
    );
}

export function emptyState(title, description = "", action = null) {
    return el(
        "div",
        { class: "empty" },
        el("strong", {}, title),
        description ? el("div", {}, description) : null,
        action ? el("div", { class: "cluster", style: { justifyContent: "center", marginTop: "1rem" } }, action) : null
    );
}

export function pagination({ count, page, pageSize = 20, onPage }) {
    const totalPages = Math.max(1, Math.ceil((count || 0) / pageSize));
    if (totalPages <= 1) {
        return el(
            "div",
            { class: "pagination" },
            el("span", { class: "muted small" }, `Всего: ${count || 0}`)
        );
    }
    const prevButton = el(
        "button",
        {
            type: "button",
            class: "btn btn--secondary btn--sm",
            disabled: page <= 1,
            onclick: () => onPage(page - 1),
        },
        "← Назад"
    );
    const nextButton = el(
        "button",
        {
            type: "button",
            class: "btn btn--secondary btn--sm",
            disabled: page >= totalPages,
            onclick: () => onPage(page + 1),
        },
        "Вперёд →"
    );
    return el(
        "nav",
        { class: "pagination", "aria-label": "Постраничная навигация" },
        el("span", { class: "muted small" }, `Всего: ${count || 0}`),
        el(
            "div",
            { class: "pagination__pages" },
            prevButton,
            el("span", { class: "small" }, `Страница ${page} из ${totalPages}`),
            nextButton
        )
    );
}

export function inlineLoadingRow(text = "Подождите…") {
    return el("div", { class: "loading-panel", role: "status" }, spinner(), el("span", {}, text));
}
