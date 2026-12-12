import { Link, useLocation } from "react-router"
import { breadcrumbModel } from "../../navigation/breadcrumbModel"
import { useBreadcrumbLabelReader } from "../../navigation/BreadcrumbLabelContext"
import "../authoring/authoring.css"

// A recorded list search already on the link wins for every key it holds. The page's own query (the
// perspective) is appended to a bare path, and to a recorded search only for the keys it lacks: the
// list's filters and page come back as recorded, under the perspective the page is read under.
function withQuery(to: string, query: string): string {
    if (query === "") return to
    const at = to.indexOf("?")
    if (at < 0) return `${to}${query}`
    const recorded = new URLSearchParams(to.slice(at + 1))
    const additions = new URLSearchParams(query.startsWith("?") ? query.slice(1) : query)
    for (const [key, value] of additions) {
        if (!recorded.has(key)) recorded.append(key, value)
    }
    return `${to.slice(0, at)}?${recorded.toString()}`
}
const sectionQuery = (section: string | undefined): string =>
    section === undefined ? "" : `?section=${encodeURIComponent(section)}`

// The one breadcrumb for a page (docs/reference/portal-behavior.md §4.8, UI_STYLE_GUIDE §8 and §10a.1).
//
// The trail follows the history entry's validated task origin: the task the person started from the
// Navbar (or an adapted legacy return key, or the route's defaults after a direct entry), never a guess
// from where the record lives. Ancestors are ordinary links, each carrying the task cut back to that
// ancestor. The current page is plain text marked `aria-current="page"`.
//
// Names: an ancestor shows a name only when a page in this tab read it under the same authority and
// registered it (navigation/BreadcrumbLabelContext). Otherwise it shows the generic noun ("Party",
// "Character"). A label never enters history, a URL or storage, and showing it grants nothing: following
// the link is authorized by the server as any navigation is.
//
// `current` is the page's own heading text when it has an authorized one (a party's name); without it
// the route's generic noun is used.
//
// `omit` drops ancestors by route id for a page that cannot know whether the person may open them (the
// inventory-only reader's page is not told the character's other sections, so it does not offer a link
// to the record). The remaining trail and the current page are unchanged.
//
// `sections` names the section an ancestor opens on, by route id, for an ancestor that is a staged page
// (the Run session returns to the stage the encounter belongs to). It is a destination query on the
// link, never part of the task, and it is the page's own knowledge, so it is the same after a direct entry.
//
// `queries` is the same for a whole query string (`?character_id=…`), by route id: an ancestor list
// opened under the perspective the page is read under (Quests and Knowledge). It is a destination query
// the page already holds in its own address, never router state, and it wins over `sections`.
export function TaskBreadcrumb({
    current,
    omit = [],
    sections = {},
    queries = {},
}: {
    current?: string | null
    omit?: readonly string[]
    sections?: Readonly<Record<string, string>>
    queries?: Readonly<Record<string, string>>
}) {
    const location = useLocation()
    const labelFor = useBreadcrumbLabelReader()
    const model = breadcrumbModel(location.pathname, location.state)
    // A page that is the top of its task (a Navbar destination) has no ancestors, and a breadcrumb of
    // only the current page says nothing the heading does not: nothing is rendered.
    const ancestors = model === null ? [] : model.ancestors.filter((crumb) => !omit.includes(crumb.ref.route))
    if (model === null || ancestors.length === 0) return null
    const currentLabel = current !== undefined && current !== null && current !== "" ? current : model.current.generic
    return (
        <nav className="authoring-page__breadcrumb task-breadcrumb" aria-label="Breadcrumb">
            <ol className="task-breadcrumb__list">
                {ancestors.map((crumb) => (
                    <li key={`${crumb.ref.route}:${Object.values(crumb.ref.params).join("/")}`}>
                        <Link
                            to={withQuery(crumb.to, queries[crumb.ref.route] ?? sectionQuery(sections[crumb.ref.route]))}
                            state={crumb.state}
                        >
                            {(crumb.named ? labelFor(crumb.ref.route, crumb.ref.params) : undefined) ?? crumb.generic}
                        </Link>
                    </li>
                ))}
                <li>
                    <span aria-current="page">{currentLabel}</span>
                </li>
            </ol>
        </nav>
    )
}
