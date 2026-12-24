import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as B

B.Dialog {
    id: root

    required property Motion motion

    property WindowAnimator animator: null

    property bool particlesEnabled: true

    readonly property var tk: motion.tokens

    modal: true
    focus: true

    padding: 20

    closePolicy: Popup.CloseOnEscape

    background: Rectangle {
        radius: root.tk.rad4
        color: root.tk.bgPanel

        border.width: 1
        border.color: root.tk.lineSubtle
    }

    enter: Transition {
        ParallelAnimation {
            NumberAnimation {
                property: "opacity"

                from: 0
                to: 1

                duration: root.motion.ms(root.motion.d3)
                easing.type: Easing.OutCubic
            }

            NumberAnimation {
                property: "scale"

                from: root.motion.animated ? 0.965 : 1
                to: 1

                duration: root.motion.ms(root.motion.d3)
                easing.type: Easing.OutCubic
            }
        }
    }

    exit: Transition {
        ParallelAnimation {
            NumberAnimation {
                property: "opacity"

                to: 0

                duration: root.motion.ms(root.motion.d2)
                easing.type: Easing.InOutCubic
            }

            NumberAnimation {
                property: "scale"

                to: root.motion.animated ? 0.985 : 1

                duration: root.motion.ms(root.motion.d2)
                easing.type: Easing.InOutCubic
            }
        }
    }

    onOpened: {
        if (animator && particlesEnabled && motion.allowParticles)
            animator.appear(background)
    }

    onAboutToHide: {
        if (animator && particlesEnabled && motion.allowParticles)
            animator.disappear(background)
    }
}
