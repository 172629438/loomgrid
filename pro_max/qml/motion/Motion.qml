import QtQuick

// LoomGrid Motion 2.0 · 仪器级克制。
// 动效只负责三件事：状态确认、空间连续性、进度感知。
// 不再有全屏粒子、随机扰动或回弹过冲。
QtObject {
    id: root

    required property var tokens

    // 用户关闭界面动画，或系统开启“减少动态效果”。
    property bool enabled: true
    property bool reduceMotion: false
    // 仅跳过首次窗口入场（设置里的 skip_animation），不影响其余交互。
    property bool skipIntro: false

    readonly property bool animated: enabled && !reduceMotion
    readonly property bool introEnabled: animated && !skipIntro

    // 兼容旧调用；语义 alias 由下面四个值提供。
    readonly property int d1: Math.max(1, Math.round(tokens.dur1 || 120))
    readonly property int d2: Math.max(1, Math.round(tokens.dur2 || 200))
    readonly property int d3: Math.max(1, Math.round(tokens.dur3 || 320))
    readonly property int d4: Math.max(1, Math.round(tokens.dur4 || 480))

    readonly property int hoverMs: Math.max(0, Math.round(tokens.motionHover || 90))
    readonly property int stateMs: Math.max(0, Math.round(tokens.motionState || 140))
    readonly property int enterMs: Math.max(0, Math.round(tokens.motionEnter || 220))
    readonly property int exitMs: Math.max(0, Math.round(tokens.motionExit || 130))
    readonly property int liftPx: Math.max(0, Math.round(tokens.motionLift || 6))

    readonly property int toastLimit: 3

    function ms(normalDuration) {
        return animated ? Math.max(0, Math.round(normalDuration)) : 0
    }

    function clamp(value, lo, hi) {
        return Math.max(lo, Math.min(hi, value))
    }
}
