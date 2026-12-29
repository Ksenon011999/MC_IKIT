import { api, queryString } from "../api.js";
import {
    el,
    emptyState,
    formField,
    formatDateOnly,
    formatDateTime,
    pageHead,
    pagination,
    problemAlert,
    renderLoading,
    replace,
    statusBadge,
    userLabel,
} from "../ui.js";

const PAGE_SIZE = 10;
const ALL_SCOPES = [
    { value: "all", label: "Все доступные" },
    { value: "my", label: "Мои заявки" },
    { value: "incoming", label: "Входящие" },
    { value: "assigned", label: "Назначенные мне" },
];
const MY_SCOPES = [{ value: "my", label: "Мои заявки" }];
const STATUS_OPTIONS = [
    ["", "Все статусы"],
    ["pending", "На согласовании"],
    ["approved", "Одобрена"],
    ["rejected", "Отклонена"],
    ["cancelled", "Отозвана"],
];

function buildApplicationsUrl({ scope, status, event, page }) {
    return `/workflow/applications${queryString({ scope, status, event, page })}`;
}

function renderApplicationsTable(applications, { showApplicant }) {
    const headers = [
        ...(showApplicant ? ["Участник"] : []),
        "Мероприятие",
        "Дата подачи",
        "Статус",
        "Действие",
    ];
    return el(
        "div",
        { class: "card table-panel" },
        el(
            "div",
            { class: "table-wrap" },
            el(
                "table",
                { class: "applications-table" },
                el(
                    "thead",
                    {},
                    el(
                        "tr",
                        {},
                        headers.map((label) => el("th", { scope: "col" }, label))
                    )
                ),
                el(
                    "tbody",
                    {},
                    applications.map((application) =>
                        el(
                            "tr",
                            {},
                            showApplicant
                                ? el("td", {}, userLabel(application.applicant))
                                : null,
                            el(
                                "td",
                                {},
                                el("span", { class: "cell-title" }, application.event.title),
                                el(
                                    "span",
                                    { class: "muted small" },
                                    `${formatDateOnly(application.event.date)} · ${
                                        application.event.place
                                    }`
                                )
                            ),
                            el("td", {}, formatDateTime(application.created_at)),
                            el("td", {}, statusBadge(application.status)),
                            el(
                                "td",
                                {},
                                el(
                                    "a",
                                    {
                                        href: `/workflow/applications/${application.id}`,
                                        "data-link": true,
                                        class: "btn btn--primary btn--sm",
                                    },
                                    "Открыть",
                                    el("span", { class: "sr-only" }, ` заявку №${application.id}`)
                                )
                            )
                        )
                    )
                )
            )
        )
    );
}

export async function render(container, ctx) {
    const scopes = ctx.user.is_pro ? ALL_SCOPES : MY_SCOPES;
    const requestedScope = ALL_SCOPES.some((item) => item.value === ctx.query.scope)
        ? ctx.query.scope
        : "";
    const scope = ctx.user.is_pro ? requestedScope || "all" : "my";
    const status = STATUS_OPTIONS.some(([value]) => value === ctx.query.status)
        ? ctx.query.status
        : "";
    const eventFilter = ctx.query.event || "";
    const page = Math.max(1, Number.parseInt(ctx.query.page || "1", 10) || 1);
    const isOwnView = scope === "my";

    const tabs =
        scopes.length > 1
            ? el(
                  "nav",
                  { class: "tabs", "aria-label": "Разделы заявок" },
                  scopes.map((item) =>
                      el(
                          "a",
                          {
                              href: buildApplicationsUrl({
                                  scope: item.value,
                                  status,
                                  event: eventFilter,
                              }),
                              "data-link": true,
                              "aria-current": item.value === scope ? "page" : null,
                          },
                          item.label
                      )
                  )
              )
            : null;

    const statusSelect = el(
        "select",
        { id: "applications-status", name: "status" },
        ...STATUS_OPTIONS.map(([value, label]) => el("option", { value }, label))
    );
    statusSelect.value = status;
    const eventInput = el("input", {
        type: "number",
        id: "applications-event",
        name: "event",
        min: "1",
        step: "1",
        value: eventFilter,
        placeholder: "ID мероприятия",
    });

    const filters = el(
        "form",
        { class: "card filters", novalidate: true },
        el(
            "div",
            { class: "form-row" },
            formField({ id: "applications-status", label: "Статус заявки", control: statusSelect }),
            formField({
                id: "applications-event",
                label: "Мероприятие",
                control: eventInput,
                hint: "ID мероприятия, если нужно отфильтровать список.",
            })
        ),
        el(
            "div",
            { class: "toolbar", style: { marginTop: "1rem" } },
            el("button", { type: "submit", class: "btn btn--primary" }, "Показать"),
            el(
                "button",
                {
                    type: "button",
                    class: "btn btn--secondary",
                    onclick: () => ctx.navigate(buildApplicationsUrl({ scope })),
                },
                "Сбросить фильтры"
            )
        )
    );

    filters.addEventListener("submit", (event) => {
        event.preventDefault();
        ctx.navigate(
            buildApplicationsUrl({
                scope,
                status: statusSelect.value,
                event: eventInput.value.trim(),
            })
        );
    });

    const results = el("div");
    replace(
        container,
        pageHead({
            title: isOwnView ? "Мои заявки" : "Управление заявками",
            description: isOwnView
                ? "Ваши заявки на участие: мероприятие, дата подачи и текущий статус."
                : "Заявки участников: мероприятие, дата подачи, статус и переход к карточке заявки для доступных действий.",
        }),
        tabs,
        filters,
        results
    );
    renderLoading(results, "Загружаем заявки…");

    try {
        const data = await api.get(
            `/applications/${queryString({
                scope,
                status,
                event: eventFilter,
                page,
                page_size: PAGE_SIZE,
            })}`,
            { signal: ctx.signal }
        );
        if (ctx.signal.aborted) return;

        const hasFilters = Boolean(status || eventFilter);
        if (!data.results.length) {
            replace(
                results,
                emptyState(
                    hasFilters ? "Заявок с такими условиями нет" : "Заявок пока нет",
                    hasFilters
                        ? "Попробуйте изменить фильтр или выбрать другой раздел."
                        : isOwnView
                        ? "Подайте заявку из карточки мероприятия — она появится здесь."
                        : "Когда участники подадут заявки на ваши мероприятия, они появятся здесь.",
                    hasFilters
                        ? el(
                              "button",
                              {
                                  type: "button",
                                  class: "btn btn--secondary",
                                  onclick: () => ctx.navigate(buildApplicationsUrl({ scope })),
                              },
                              "Сбросить фильтры"
                          )
                        : el(
                              "a",
                              {
                                  href: "/workflow/events",
                                  "data-link": true,
                                  class: "btn btn--primary",
                              },
                              "Перейти к мероприятиям"
                          )
                )
            );
            return;
        }

        replace(
            results,
            renderApplicationsTable(data.results, { showApplicant: !isOwnView }),
            pagination({
                count: data.count,
                page,
                pageSize: PAGE_SIZE,
                onPage: (nextPage) =>
                    ctx.navigate(
                        buildApplicationsUrl({
                            scope,
                            status,
                            event: eventFilter,
                            page: nextPage > 1 ? nextPage : "",
                        })
                    ),
            })
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        replace(
            results,
            problemAlert(error, "Не удалось загрузить список заявок"),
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
