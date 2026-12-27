import QtQuick

// 顶层窗口的进场 / 退场：只动 contentItem 的 opacity/scale（合成器友好，
// 不依赖平台窗口透明合成）。窗口底色先铺好，内容 0.985→1 淡入；退场 150ms 淡出。
// reduced-motion 时 enter() 直接到位、leave() 直接发 finished()（调用方照常 hide）。
QtObject {
    id: fade

    property Item target: null
    property int inDuration: 260
    property int outDuration: 150
    property real enterScale: 0.985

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

    // QtObject 没有默认属性：动画对象挂在具名属性上。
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
            to: 0.99
            duration: theme.motionOn ? fade.outDuration : 0
            easing.type: Easing.InCubic
        }

        onFinished: fade.finished()
    }
}
