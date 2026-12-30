import QtQuick

// 顶层窗口进出场：内容淡入 + 0.8% 轻缩放。缩放只用于消除窗口突然出现的硬切，
// 不移动窗口几何（由系统/用户控制），也不做回弹。
// reduced-motion 时 enter/leave 立即到位。
QtObject {
    id: fade

    property Item target: null
    // 跟随配色套件的过渡节奏（jade 更舒缓、steel 更利落）；缺省回退原值。
    property int inDuration: (typeof theme !== 'undefined' && theme.motionEnter) ? theme.motionEnter : 220
    property int outDuration: (typeof theme !== 'undefined' && theme.motionExit) ? theme.motionExit : 120
    property real enterScale: 0.992
    property real exitScale: 0.997

    signal finished()

    function enter() {
        if (!target)
            return
        enterAnim.stop()
        leaveAnim.stop()
        if (!theme.motionOn) {
            target.opacity = 1
            target.scale = 1
            return
        }
        target.opacity = 0
        target.scale = enterScale
        enterAnim.start()
    }

    function leave() {
        enterAnim.stop()
        leaveAnim.stop()
        if (!target || !theme.motionOn) {
            finished()
            return
        }
        leaveAnim.start()
    }

    function cancel() {
        enterAnim.stop()
        leaveAnim.stop()
        if (target) {
            target.opacity = 1
            target.scale = 1
        }
    }

    property ParallelAnimation enterAnim: ParallelAnimation {
        NumberAnimation {
            target: fade.target
            property: "opacity"
            to: 1
            duration: theme.motionOn ? fade.inDuration : 0
            easing.type: Easing.OutCubic
        }
        NumberAnimation {
            target: fade.target
            property: "scale"
            to: 1
            duration: theme.motionOn ? fade.inDuration : 0
            easing.type: Easing.OutCubic
        }
    }

    property ParallelAnimation leaveAnim: ParallelAnimation {
        NumberAnimation {
            target: fade.target
            property: "opacity"
            to: 0
            duration: theme.motionOn ? fade.outDuration : 0
            easing.type: Easing.InCubic
        }
        NumberAnimation {
            target: fade.target
            property: "scale"
            to: fade.exitScale
            duration: theme.motionOn ? fade.outDuration : 0
            easing.type: Easing.InCubic
        }
        onFinished: fade.finished()
    }
}
