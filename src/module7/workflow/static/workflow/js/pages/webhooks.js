import { api, queryString } from "../api.js";
import {
    WEBHOOK_EVENT_LABELS,
    confirmDialog,
    el,
    emptyState,
    formField,
    formatDateTime,
    pageHead,
    pagination,
    problemAlert,
    renderLoading,
    replace,
    setButtonLoading,
    toast,
} from "../ui.js";

const PAGE_SIZE = 10;
const EVENT_KEYS = Object.keys(WEBHOOK_EVENT_LABELS);

async function copyText(text) {
    if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        return;
    }
    const area = el("textarea", { style: { position: "fixed", opacity: "0" } });
    area.value = text;
    document.body.append(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    if (!ok) throw new Error("Clipboard is unavailable");
}

export async function render(container, ctx) {
    const page = Math.max(1, Number.parseInt(ctx.query.page || "1", 10) || 1);
    const currentUrl = () => window.location.pathname + window.location.search;

    const urlId = "webhook-url";
    const descriptionId = "webhook-description";
    const activeId = "webhook-active";
    const urlInput = el("input", {
        type: "url",
        id: urlId,
        name: "url",
        maxlength: "500",
        required: true,
        placeholder: "https://example.org/hooks/applications",
        autocomplete: "url",
    });
    const descriptionInput = el("input", {
        type: "text",
        id: descriptionId,
        name: "description",
        maxlength: "255",
        placeholder: "Например, интеграция с учебным порталом",
    });
    const activeCheckbox = el("input", {
        type: "checkbox",
        id: activeId,
        name: "is_active",
        checked: true,
    });

    const eventCheckboxes = EVENT_KEYS.map((eventKey, index) => {
        const input = el("input", {
            type: "checkbox",
            id: `webhook-event-${index}`,
            name: "events",
            value: eventKey,
        });
        return { key: eventKey, input, id: `webhook-event-${index}` };
    });

    const urlError = el("div", { class: "field-error", id: "webhook-url-error", hidden: true });
    const eventsError = el("div", { class: "field-error", id: "webhook-events-error", hidden: true });
    const formError = el("div", { hidden: true });
    const formTitle = el("h2", {}, "Новая webhook-подписка");
    const submitButton = el(
        "button",
        { type: "submit", class: "btn btn--primary" },
        "Создать подписку"
    );
    const cancelEditButton = el(
        "button",
        { type: "button", class: "btn btn--ghost", hidden: true },
        "Отмена редактирования"
    );

    let editingId = null;

    const clearFormErrors = () => {
        formError.hidden = true;
        for (const [node, control] of [
            [urlError, urlInput],
            [eventsError, null],
        ]) {
            node.textContent = "";
            node.hidden = true;
            if (control) control.removeAttribute("aria-invalid");
        }
    };

    function resetForm() {
        editingId = null;
        urlInput.value = "";
        descriptionInput.value = "";
        activeCheckbox.checked = true;
        eventCheckboxes.forEach(({ input }) => {
            input.checked = false;
        });
        formTitle.textContent = "Новая webhook-подписка";
        submitButton.textContent = "Создать подписку";
        cancelEditButton.hidden = true;
        clearFormErrors();
    }

    function fillForm(webhook) {
        editingId = webhook.id;
        urlInput.value = webhook.url || "";
        descriptionInput.value = webhook.description || "";
        activeCheckbox.checked = Boolean(webhook.is_active);
        const selected = new Set(webhook.events || []);
        eventCheckboxes.forEach(({ key, input }) => {
            input.checked = selected.has(key);
        });
        formTitle.textContent = `Редактирование подписки №${webhook.id}`;
        submitButton.textContent = "Сохранить изменения";
        cancelEditButton.hidden = false;
        clearFormErrors();
        formCard.scrollIntoView({ behavior: "smooth", block: "start" });
        urlInput.focus({ preventScroll: true });
    }

    cancelEditButton.addEventListener("click", resetForm);

    const urlField = formField({
        id: urlId,
        label: "URL получателя",
        control: urlInput,
        required: true,
        hint: "Только http или https. Сервер отправит POST с JSON и подписью HMAC-SHA256.",
    });
    urlInput.setAttribute("aria-describedby", "webhook-url-hint webhook-url-error");
    const eventsFieldset = el(
        "fieldset",
        {
            class: "field",
            style: { border: "0", padding: "0", margin: "0" },
            "aria-describedby": "webhook-events-hint webhook-events-error",
        },
        el("legend", { class: "field-label", style: { padding: "0", marginBottom: "0.35rem" } }, "События"),
        el(
            "div",
            { class: "checkbox-grid" },
            eventCheckboxes.map(({ key, input, id }) =>
                el(
                    "label",
                    { class: "checkbox-row", for: id },
                    input,
                    el("span", {}, WEBHOOK_EVENT_LABELS[key])
                )
            )
        ),
        el(
            "div",
            { class: "hint", id: "webhook-events-hint" },
            "Если не выбрано ни одного события, подписка получает все события заявок."
        ),
        eventsError
    );

    const form = el(
        "form",
        { class: "form-grid", novalidate: true },
        formError,
        formField({ id: descriptionId, label: "Описание", control: descriptionInput }),
        eventsFieldset,
        el(
            "label",
            { class: "checkbox-row", for: activeId },
            activeCheckbox,
            el("span", {}, "Подписка активна")
        ),
        el("div", { class: "toolbar" }, submitButton, cancelEditButton)
    );

    // Переставляем URL-поле первым после заголовка формы без дублирования.
    form.insertBefore(urlField, form.firstChild);
    form.insertBefore(urlError, urlField.nextSibling);

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearFormErrors();
        const urlValue = urlInput.value.trim();
        let valid = true;
        if (!urlValue) {
            urlError.textContent = "Укажите URL получателя.";
            urlError.hidden = false;
            urlInput.setAttribute("aria-invalid", "true");
            valid = false;
        } else {
            try {
                const parsed = new URL(urlValue);
                if (!["http:", "https:"].includes(parsed.protocol) || !parsed.hostname) {
                    throw new Error("Unsupported protocol");
                }
            } catch {
                urlError.textContent = "Введите корректный http(s)-адрес.";
                urlError.hidden = false;
                urlInput.setAttribute("aria-invalid", "true");
                valid = false;
            }
        }
        if (!valid) {
            urlInput.focus();
            return;
        }

        const body = {
            url: urlValue,
            description: descriptionInput.value.trim(),
            events: eventCheckboxes.filter(({ input }) => input.checked).map(({ key }) => key),
            is_active: activeCheckbox.checked,
        };
        setButtonLoading(submitButton, true, editingId ? "Сохраняем…" : "Создаём…");
        try {
            if (editingId !== null) {
                await api.patch(`/webhooks/${editingId}/`, body);
                toast(`Подписка №${editingId} обновлена`, "success");
            } else {
                const created = await api.post("/webhooks/", body);
                toast(`Подписка №${created.id} создана. Секрет доступен в карточке подписки.`, "success");
            }
            ctx.navigate(currentUrl(), { replace: true });
        } catch (error) {
            if (error?.name === "AbortError") return;
            setButtonLoading(submitButton, false);
            const urlMessage = error.fieldMessage?.("url") || "";
            const eventsMessage =
                error.fieldMessage?.("events") || error.fieldMessage?.("description") || "";
            if (urlMessage) {
                urlError.textContent = urlMessage;
                urlError.hidden = false;
                urlInput.setAttribute("aria-invalid", "true");
            }
            if (eventsMessage) {
                eventsError.textContent = eventsMessage;
                eventsError.hidden = false;
            }
            replace(formError, problemAlert(error, "Не удалось сохранить подписку"));
            formError.hidden = false;
            formError.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    });

    const formCard = el("section", { class: "card" }, formTitle, form);
    const pageError = el("div", { hidden: true });
    const listContainer = el("div");

    replace(
        container,
        pageHead({
            title: "Webhook-подписки",
            description:
                "Исходящие HTTP-уведомления о событиях заявок. Каждая доставка подписывается HMAC-SHA256 секретом подписки и выполняется только после успешного изменения.",
        }),
        formCard,
        el(
            "div",
            { class: "stack", style: { marginTop: "1.25rem" } },
            el("h2", { style: { margin: "0" } }, "Мои подписки"),
            pageError,
            listContainer
        )
    );
    renderLoading(listContainer, "Загружаем webhook-подписки…");

    try {
        const data = await api.get(
            `/webhooks/${queryString({ page, page_size: PAGE_SIZE })}`,
            { signal: ctx.signal }
        );
        if (ctx.signal.aborted) return;

        if (!data.results.length) {
            replace(
                listContainer,
                emptyState(
                    "Webhook-подписок пока нет",
                    "Создайте подписку в форме выше, чтобы получать события заявок на свой сервер."
                )
            );
            return;
        }

        const cards = data.results.map((webhook) => {
            const secretText = el("div", { class: "secret-box mono" }, webhook.secret);
            const copyButton = el(
                "button",
                { type: "button", class: "btn btn--secondary btn--sm" },
                "Скопировать секрет"
            );
            copyButton.addEventListener("click", async () => {
                try {
                    await copyText(webhook.secret);
                    toast("Секрет скопирован в буфер обмена", "success");
                } catch {
                    toast("Не удалось скопировать секрет. Выделите его вручную.", "error");
                    secretText.focus?.();
                }
            });

            const editButton = el(
                "button",
                { type: "button", class: "btn btn--secondary btn--sm" },
                "Редактировать"
            );
            editButton.addEventListener("click", () => fillForm(webhook));

            const toggleButton = el(
                "button",
                { type: "button", class: "btn btn--secondary btn--sm" },
                webhook.is_active ? "Приостановить" : "Включить"
            );
            toggleButton.addEventListener("click", async () => {
                pageError.hidden = true;
                setButtonLoading(toggleButton, true);
                try {
                    await api.patch(`/webhooks/${webhook.id}/`, {
                        is_active: !webhook.is_active,
                    });
                    toast(
                        webhook.is_active
                            ? `Подписка №${webhook.id} приостановлена`
                            : `Подписка №${webhook.id} включена`,
                        "success"
                    );
                    ctx.navigate(currentUrl(), { replace: true });
                } catch (error) {
                    if (error?.name === "AbortError") return;
                    setButtonLoading(toggleButton, false);
                    replace(pageError, problemAlert(error, "Не удалось изменить статус подписки"));
                    pageError.hidden = false;
                }
            });

            const deleteButton = el(
                "button",
                { type: "button", class: "btn btn--danger btn--sm" },
                "Удалить"
            );
            deleteButton.addEventListener("click", async () => {
                pageError.hidden = true;
                const confirmed = await confirmDialog({
                    title: "Удалить webhook-подписку?",
                    message: `Подписка на ${webhook.url} будет удалена. История доставок также будет удалена.`,
                    confirmLabel: "Удалить",
                    danger: true,
                });
                if (!confirmed) return;
                setButtonLoading(deleteButton, true, "Удаляем…");
                try {
                    await api.delete(`/webhooks/${webhook.id}/`);
                    toast(`Подписка №${webhook.id} удалена`, "success");
                    ctx.navigate(currentUrl(), { replace: true });
                } catch (error) {
                    if (error?.name === "AbortError") return;
                    setButtonLoading(deleteButton, false);
                    replace(pageError, problemAlert(error, "Не удалось удалить подписку"));
                    pageError.hidden = false;
                }
            });

            const eventText = webhook.events?.length
                ? webhook.events.map((key) => WEBHOOK_EVENT_LABELS[key] || key).join(" · ")
                : "Все события";

            return el(
                "article",
                { class: "card list-card" },
                el(
                    "div",
                    { class: "list-card__head" },
                    el(
                        "h3",
                        {
                            class: "list-card__title",
                            style: { overflowWrap: "anywhere", margin: "0" },
                        },
                        webhook.url
                    ),
                    el(
                        "span",
                        {
                            class: `badge ${
                                webhook.is_active ? "badge--approved" : "badge--cancelled"
                            }`,
                        },
                        webhook.is_active ? "Активна" : "Выключена"
                    )
                ),
                webhook.description
                    ? el("p", { class: "muted", style: { margin: "0" } }, webhook.description)
                    : null,
                el(
                    "div",
                    { class: "meta-row" },
                    el("span", {}, "События: ", el("strong", {}, eventText)),
                    el("span", {}, "Создана: ", el("strong", {}, formatDateTime(webhook.created_at))),
                    el("span", {}, "Обновлена: ", el("strong", {}, formatDateTime(webhook.updated_at)))
                ),
                el(
                    "details",
                    {},
                    el("summary", { class: "small" }, "Секрет подписи и проверка"),
                    el(
                        "div",
                        { class: "stack", style: { marginTop: "0.6rem", gap: "0.5rem" } },
                        secretText,
                        el(
                            "div",
                            { class: "cluster" },
                            copyButton,
                            el(
                                "span",
                                { class: "muted small" },
                                "Заголовок запроса: X-Webhook-Signature: sha256=<HMAC-SHA256>"
                            )
                        )
                    )
                ),
                el("div", { class: "toolbar" }, editButton, toggleButton, deleteButton)
            );
        });

        replace(
            listContainer,
            el("div", { class: "item-list" }, cards),
            pagination({
                count: data.count,
                page,
                pageSize: PAGE_SIZE,
                onPage: (nextPage) =>
                    ctx.navigate(
                        `/workflow/webhooks${queryString({
                            page: nextPage > 1 ? nextPage : "",
                        })}`
                    ),
            })
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            listContainer,
            problemAlert(error, "Не удалось загрузить webhook-подписки"),
            el(
                "button",
                {
                    type: "button",
                    class: "btn btn--primary",
                    style: { marginTop: "0.8rem" },
                    onclick: () => ctx.navigate(currentUrl(), { replace: true }),
                },
                "Повторить"
            )
        );
    }
}
