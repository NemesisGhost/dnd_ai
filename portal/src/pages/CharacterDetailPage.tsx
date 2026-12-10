import { DetailPanel } from "../components/DetailPanel"
import { FactGrid } from "../components/FactGrid"
import { HitPointsMeter } from "../components/HitPointsMeter"
import { CharacterPublicProfilePanel } from "../components/characters/CharacterPublicProfilePanel"
import { ControllerHitPointsSection } from "../components/characters/ControllerHitPointsSection"
import { ControllerResourcesSection } from "../components/characters/ControllerResourcesSection"
import { ControllerConditionsSection } from "../components/characters/ControllerConditionsSection"
import type { CharacterLive } from "../components/characters/ControllerHitPointsSection"
import { isPublicTier } from "../types/character"
import type { CharacterRead } from "../types/character"

interface CharacterDetailPageProps {
    character: CharacterRead
    // How the page reads this character again in place. Without it (a page that cannot) no change is offered:
    // a control that changes the character is never shown on numbers the page cannot refresh.
    live?: CharacterLive
}

// The reading panels of the restricted World character read model: only the fields the
// audience-safe response carries. They share the World readers' panel and fact vocabulary, but are
// not the character sheet. Shared by the reader and the editors' workspace.
export function CharacterPanels({
    character,
    live,
}: CharacterDetailPageProps) {
    // The public tier has no live definition, state or mechanics to read: only the released profile.
    if (isPublicTier(character)) {
        return (
            <div className="world-detail__panel-grid">
                <CharacterPublicProfilePanel profile={character.public_profile} />
            </div>
        )
    }

    const conditions = character.conditions
    const resources = character.resources

    const hasFullDetails = Array.isArray(conditions) && Array.isArray(resources)
    // The released profile, apart from the live Overview and never merged with it. Shown only when
    // the answer carries one: a withheld or unreleased profile leaves no trace.
    const releasedProfile =
        character.sections?.public_profile === true && character.public_profile != null
            ? character.public_profile
            : null

    return (
        <>
            <div className="world-detail__panel-grid">
                <DetailPanel title="Overview" headingId="character-overview-heading">
                    <FactGrid
                        items={[
                            { key: "species", label: "Species", value: character.species_code },
                            { key: "size", label: "Size", value: character.size_category },
                        ]}
                    />
                </DetailPanel>
                {releasedProfile !== null ? <CharacterPublicProfilePanel profile={releasedProfile} /> : null}
                {hasFullDetails ? (
                    <>
                        <DetailPanel title="Current state" headingId="character-current-state-heading">
                            <FactGrid
                                items={[
                                    {
                                        key: "hit-points",
                                        label: "Hit points",
                                        value:
                                            character.current_hit_points !== null &&
                                            character.maximum_hit_points !== null ? (
                                                <HitPointsMeter
                                                    currentHitPoints={character.current_hit_points}
                                                    maximumHitPoints={character.maximum_hit_points}
                                                />
                                            ) : (
                                                "Not recorded"
                                            ),
                                    },
                                    {
                                        key: "temporary-hit-points",
                                        label: "Temporary hit points",
                                        value: character.temporary_hit_points ?? "Not recorded",
                                    },
                                    {
                                        key: "exhaustion",
                                        label: "Exhaustion level",
                                        value: character.exhaustion_level ?? "Not recorded",
                                    },
                                    {
                                        key: "death-save-successes",
                                        label: "Death save successes",
                                        value: character.death_save_successes ?? "Not recorded",
                                    },
                                    {
                                        key: "death-save-failures",
                                        label: "Death save failures",
                                        value: character.death_save_failures ?? "Not recorded",
                                    },
                                ]}
                            />
                            {live !== undefined ? <ControllerHitPointsSection character={character} live={live} /> : null}
                            {live !== undefined ? <ControllerResourcesSection character={character} live={live} /> : null}
                            {live !== undefined ? <ControllerConditionsSection character={character} live={live} /> : null}
                        </DetailPanel>
                        <DetailPanel
                            title="Conditions"
                            headingId="character-conditions-heading"
                            isEmpty={conditions.length === 0}
                            emptyState={<p className="detail-panel__empty">No conditions are currently recorded.</p>}
                        >
                            <ul className="world-detail__list">
                                {conditions.map((condition) => (
                                    <li key={condition.condition_code}>
                                        <strong>{condition.condition_code}</strong>
                                        {condition.source_description !== null && (
                                            <>{" - "}{condition.source_description}</>
                                        )}
                                    </li>
                                ))}
                            </ul>
                        </DetailPanel>
                        <DetailPanel
                            title="Resources"
                            headingId="character-details-resources-heading"
                            isEmpty={resources.length === 0}
                            emptyState={<p className="detail-panel__empty">No resources are currently recorded.</p>}
                        >
                            <ul className="world-detail__list">
                                {resources.map((resource) => (
                                    <li key={resource.resource_code}>
                                        <strong>{resource.resource_code}</strong> {": "} {resource.current_amount} /{" "} {resource.maximum_amount}
                                    </li>
                                ))}
                            </ul>
                        </DetailPanel>
                    </>
                ) : null}
            </div>
            {hasFullDetails ? null : <p>Additional character details are not available.</p>}
        </>
    )
}

export function CharacterDetailPage({
    character,
    live,
}: CharacterDetailPageProps) {
    return (
        <section aria-labelledby="character-heading">
            <p className="world-detail__eyebrow">Character</p>
            <h1 id="character-heading">{character.name}</h1>
            {isPublicTier(character) ? (
                <p className="authoring-note">Only this character&apos;s public profile is available to you.</p>
            ) : null}

            <CharacterPanels character={character} live={live} />
        </section>
    )
}
