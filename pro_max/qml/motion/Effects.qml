import QtQuick
import QtQuick.Controls

Item {
    id: root

    required property Motion motion

    readonly property alias animator: windowAnimator
    readonly property alias toasts: toastManager

    readonly property alias mapping: mappingTransition
    readonly property alias blueprint: blueprintTransition
    readonly property alias tour: tourOverlay

    anchors.fill: parent

    z: 10000

    function toast(text, kind, duration) {
        return toastManager.show(
            text,
            kind === undefined ? "info" : kind,
            duration === undefined ? 3500 : duration
        )
    }

    function showTourGuide(items) {
        if (mappingTransition.live || blueprintTransition.live)
            return false

        return tourOverlay.showTourGuide(items)
    }

    function startMapping(externalProgress) {
        if (tourOverlay.live || blueprintTransition.live)
            return -1

        return mappingTransition.start(externalProgress)
    }

    function startBlueprint(colors) {
        if (tourOverlay.live || mappingTransition.live)
            return false

        return blueprintTransition.start(colors)
    }

    function reset() {
        if (mappingTransition.live)
            mappingTransition.cancel()

        if (blueprintTransition.live)
            blueprintTransition.cancel()

        if (tourOverlay.live)
            tourOverlay.cancel()

        windowAnimator.resetWindow()
        toastManager.clear()
    }

    WindowAnimator {
        id: windowAnimator

        motion: root.motion

        z: 10
    }

    ToastManager {
        id: toastManager

        motion: root.motion

        z: 20
    }

    MappingProgressTransition {
        id: mappingTransition

        motion: root.motion
    }

    BlueprintTransition {
        id: blueprintTransition

        motion: root.motion
    }

    TourOverlay {
        id: tourOverlay

        motion: root.motion
    }
}
