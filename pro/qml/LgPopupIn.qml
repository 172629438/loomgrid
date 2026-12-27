import QtQuick

// 弹层进场（Popup/Dialog 共用的 enter 过渡）：淡入 + 0.965→1 轻放大。
// Popup 的 enter 过渡作用于弹层自身（背景 + 内容），所以整块一起入场。
Transition {
    ParallelAnimation {
        NumberAnimation {
            property: "opacity"
            from: 0
            to: 1
            duration: theme.motionOn ? theme.dur2 : 0
            easing.type: Easing.OutCubic
        }
        NumberAnimation {
            property: "scale"
            from: 0.965
            to: 1
            duration: theme.motionOn ? theme.dur3 : 0
            easing.type: Easing.OutCubic
        }
    }
}
