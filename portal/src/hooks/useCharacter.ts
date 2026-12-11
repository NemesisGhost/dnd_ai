import {
    useCallback,
    useContext,
    useEffect,
    useLayoutEffect,
    useRef,
    useState,
} from "react"
import {
    CharacterRequestError,
    fetchCharacter,
} from "../api/character"
import { useSession } from "../context/SessionContext"
import { BreadcrumbLabelContext } from "../navigation/BreadcrumbLabelContext"
import type { LabelRegistry } from "../navigation/labelRegistry"
import type { CharacterRead } from "../types/character"
import type { RefetchOutcome } from "./useAuthoringResource"

export type CharacterState =
    | {
        status: "loading"
    }
    | {
        status: "success"
        character: CharacterRead
    }
    | {
        status: "unavailable"
    }
    | {
        status: "error"
        error: unknown
    }

export interface UseCharacterResult {
    state: CharacterState
    retry: () => void
    // Reads the character again in place: the answer on screen stays until the new one arrives (unlike
    // `retry`, which starts the page over), and a failed read leaves it as it is and sets `stale`. It
    // never rejects. "superseded" means the page moved to another character or a newer read took over.
    refresh: () => Promise<RefetchOutcome>
    // The latest in-place read failed and `state` is the last answer that loaded.
    stale: boolean
    // The breadcrumb-label authority under which the read behind `state` STARTED (see
    // useAuthoringResource): the only registry its answer may publish the character's name into.
    authority: LabelRegistry | null
}

interface CharacterSnapshot {
    campaignId: string
    characterId: string
    requestVersion: number
    state: CharacterState
    authority: LabelRegistry | null
}

const initialState: CharacterState = {
    status: "loading",
}

export function useCharacter(
    campaignId: string,
    characterId: string,
): UseCharacterResult {
    const { reload } = useSession()
    const [requestVersion, setRequestVersion] = useState(0)

    const [snapshot, setSnapshot] =
        useState<CharacterSnapshot>(() => ({
            campaignId,
            characterId,
            requestVersion: 0,
            state: initialState,
            authority: null,
        }))

    // The label authority now in force, read when a request starts (a ref: a change of authority must
    // not start a read).
    const registry = useContext(BreadcrumbLabelContext)
    const currentAuthority = useRef(registry)
    useLayoutEffect(() => {
        currentAuthority.current = registry
    })

    const [stale, setStale] = useState(false)
    // Which character and request the page is on, and which in-place read is the newest: an answer for
    // anything else is dropped (a read for the previous character never updates the new page).
    const live = useRef({ campaignId, characterId, requestVersion, refreshSeq: 0 })
    useLayoutEffect(() => {
        live.current.campaignId = campaignId
        live.current.characterId = characterId
        live.current.requestVersion = requestVersion
    })

    const refresh = useCallback(async (): Promise<RefetchOutcome> => {
        const mine = ++live.current.refreshSeq
        const ask = { campaignId, characterId, requestVersion }
        const current = () =>
            live.current.refreshSeq === mine &&
            live.current.campaignId === ask.campaignId &&
            live.current.characterId === ask.characterId &&
            live.current.requestVersion === ask.requestVersion
        const authority = currentAuthority.current
        try {
            const character = await fetchCharacter(campaignId, characterId)
            if (!current()) return "superseded"
            setStale(false)
            setSnapshot({ ...ask, authority, state: { status: "success", character } })
            return "ok"
        } catch (error) {
            if (!current()) return "superseded"
            if (error instanceof CharacterRequestError && error.status === 401) {
                void reload()
                return "failed"
            }
            if (error instanceof CharacterRequestError && (error.status === 403 || error.status === 404)) {
                setStale(false)
                setSnapshot({ ...ask, authority, state: { status: "unavailable" } })
                return "ok"
            }
            setStale(true)
            return "failed"
        }
    }, [campaignId, characterId, reload, requestVersion])

    const retry = useCallback(() => {
        setRequestVersion(
            (currentVersion) => currentVersion + 1,
        )
    }, [])

    const snapshotMatchesRequest =
        snapshot.campaignId === campaignId &&
        snapshot.characterId === characterId &&
        snapshot.requestVersion === requestVersion

    const state = snapshotMatchesRequest
        ? snapshot.state
        : initialState

    useEffect(() => {
        const controller = new AbortController()
        const authority = currentAuthority.current

        void fetchCharacter(
            campaignId,
            characterId,
            controller.signal,
        )
            .then((character) => {
                if (controller.signal.aborted) {
                    return
                }

                setSnapshot({
                    campaignId,
                    characterId,
                    requestVersion,
                    authority,
                    state: {
                        status: "success",
                        character,
                    },
                })
            })
            .catch((error: unknown) => {
                if (controller.signal.aborted) {
                    return
                }

                if (
                    error instanceof DOMException &&
                    error.name === "AbortError"
                ) {
                    return
                }

                if (
                    error instanceof CharacterRequestError &&
                    error.status === 401
                ) {
                    void reload()
                    return
                }

                if (
                    error instanceof CharacterRequestError &&
                    (error.status === 403 || error.status === 404)
                ) {
                    setSnapshot({
                        campaignId,
                        characterId,
                        requestVersion,
                        authority,
                        state: {
                            status: "unavailable",
                        },
                    })
                    return
                }

                setSnapshot({
                    campaignId,
                    characterId,
                    requestVersion,
                    authority,
                    state: {
                        status: "error",
                        error,
                    },
                })
            })

        return () => {
            controller.abort()
        }
    }, [
        campaignId,
        characterId,
        reload,
        requestVersion,
    ])

    return {
        state,
        retry,
        refresh,
        stale: snapshotMatchesRequest && stale,
        authority: snapshotMatchesRequest ? snapshot.authority : null,
    }
}