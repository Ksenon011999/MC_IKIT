import { api, queryString } from "../api.js";
import {
    el,
    emptyState,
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

function currentUrl(query) {
    return `/workflow/notifications${queryString(query)}`;
}

export async function render(container, ctx) {
    const unreadOnly = ctx.query.unread === "true" || ctx.query.unread === "1";
    const page = Math.max(1, Number.parseInt(ctx.query.page || "1", 10) || 1);
    const errorBox = el("div", { hidden: true });
    const listContainer = el("div");

    const unreadCheckbox = el("input", {
        type: "checkbox",
        id: "notifications-unread",
        checked: unreadOnly,
    });
    unreadCheckbox.addEventListener("change", () => {
        ctx.navigate(
            currentUrl({
                unread: unreadCheckbox.checked ? "true" : "",
            })
        );
    });

    const markAllButton = el(
        "button",
        { type: "button", class: "btn btn--secondary" },
        "Отметить все прочитанными"
    );
    markAllButton.addEventListener("click", async () => {
        errorBox.hidden = true;
        setButtonLoading(markAllButton, true, "Отмечаем…");
        try {
            const result = await api.post("/notifications/read-all/");
            if (result.updated > 0) {
                toast(`Отмечено прочитанными: ${result.updated}`, "success");
            } else {
                toast("Непрочитанных уведомлений нет", "info", 3000);
            }
            ctx.navigate(
                currentUrl({
                    unread: unreadCheckbox.checked ? "true" : "",
                    page: page > 1 ? page : "",
                }),
                { replace: true }
            );
        } catch (error) {
            if (error?.name === "AbortError") return;
            setButtonLoading(markAllButton, false);
            replace(errorBox, problemAlert(error, "Не удалось отметить уведомления"));
            errorBox.hidden = false;
            errorBox.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    });

    replace(
        container,
        pageHead({
            title: "Уведомления",
            description:
                "Изменения статусов заявок, новые входящие заявки и назначения исполнителям. Уведомления создаются только при успешных операциях.",
            actions: [markAllButton],
        }),
        el(
            "div",
            { class: "card filters" },
            el(
                "label",
                { class: "checkbox-row", for: "notifications-unread" },
                unreadCheckbox,
                el("span", {}, "Показывать только непрочитанные")
            )
        ),
        errorBox,
        listContainer
    );
    renderLoading(listContainer, "Загружаем уведомления…");

    try {
        const data = await api.get(
            `/notifications/${queryString({
                unread: unreadOnly ? "true" : "",
                page,
                page_size: PAGE_SIZE,
            })}`,
            { signal: ctx.signal }
        );
        if (ctx.signal.aborted) return;

        if (!data.results.length) {
            replace(
                listContainer,
                emptyState(
                    unreadOnly ? "Непрочитанных уведомлений нет" : "Уведомлений пока нет",
                    unreadOnly
                        ? "Все уведомления прочитаны. Снимите фильтр, чтобы увидеть историю."
                        : "Здесь появятся сообщения о заявках и изменениях их статусов."
                )
            );
            return;
        }

        const items = data.results.map((notification) => {
            const titleChildren = [];
            if (!notification.is_read) {
                titleChildren.push(el("span", { class: "dot-unread", "aria-hidden": "true" }));
                titleChildren.push(el("span", { class: "sr-only" }, "Непрочитанное: "));
            }
            titleChildren.push(notification.title);

            const actions = [];
            if (!notification.is_read) {
                const readButton = el(
                    "button",
                    { type: "button", class: "btn btn--secondary btn--sm" },
                    "Отметить прочитанным"
                );
                readButton.addEventListener("click", async () => {
                    errorBox.hidden = true;
                    setButtonLoading(readButton, true, "Отмечаем…");
                    try {
                        await api.post(`/notifications/${notification.id}/read/`);
                        toast("Уведомление отмечено прочитанным", "success");
                        ctx.navigate(
                            currentUrl({
                                unread: unreadCheckbox.checked ? "true" : "",
                                page: page > 1 ? page : "",
                            }),
                            { replace: true }
                        );
                    } catch (error) {
                        if (error?.name === "AbortError") return;
                        setButtonLoading(readButton, false);
                        replace(errorBox, problemAlert(error, "Не удалось обновить уведомление"));
                        errorBox.hidden = false;
                        errorBox.scrollIntoView({ block: "nearest", behavior: "smooth" });
                    }
                });
                actions.push(readButton);
            } else {
                actions.push(el("span", { class: "badge badge--approved" }, "Прочитано"));
            }

            return el(
                "article",
                { class: `notification-item ${notification.is_read ? "" : "unread"}` },
                el(
                    "div",
                    {},
                    el("h2", {}, titleChildren),
                    el("p", { class: "prose" }, notification.message),
                    el(
                        "div",
                        { class: "meta-row" },
                        el("span", {}, formatDateTime(notification.created_at)),
                        notification.application
                            ? el(
                                  "a",
                                  {
                                      href: `/workflow/applications/${notification.application}`,
                                      "data-link": true,
                                  },
                                  `Открыть заявку №${notification.application}`
                              )
                            : null
                    )
                ),
                el("div", { class: "notification-item__actions" }, actions)
            );
        });

        replace(
            listContainer,
            el("div", { class: "item-list" }, items),
            pagination({
                count: data.count,
                page,
                pageSize: PAGE_SIZE,
                onPage: (nextPage) =>
                    ctx.navigate(
                        currentUrl({
                            unread: unreadOnly ? "true" : "",
                            page: nextPage > 1 ? nextPage : "",
                        })
                    ),
            })
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            listContainer,
            problemAlert(error, "Не удалось загрузить уведомления"),
            el(
                "button",
                {
                    type: "button",
                    class: "btn btn--primary",
                    style: { marginTop: "0.8rem" },
                    onclick: () =>
                        ctx.navigate(window.location.pathname + window.location.search, {
                            replace: true,
                        }),
                },
                "Повторить"
            )
        );
    }
}
