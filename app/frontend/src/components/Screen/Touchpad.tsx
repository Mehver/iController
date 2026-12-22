// SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
// SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import {Component} from 'react';
import {Context} from '../../utils/Context';
import {api_touchpad, api_touchpad_reposition} from '../../api/touchpad';
import {Typography} from "@mui/material";
import i18n from '../../utils/i18n';
import {AppContextType} from '../../types';

function throttle<T extends (...args: unknown[]) => void>(func: T, limit: number): (...args: Parameters<T>) => void {
    let inThrottle = false;
    return function (this: unknown, ...args: Parameters<T>) {
        if (!inThrottle) {
            func.apply(this, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

interface TouchpadState {
    xPercent: number;
    yPercent: number;
    initialX: number;
    initialY: number;
    screenWidth: number;
    screenHeight: number;
    touchStartTime: number;
    lastTouchTime: number;
    touchCount: number;
}

class Touchpad extends Component<object, TouchpadState> {
    static contextType = Context;
    declare context: AppContextType;

    private longPressTimer: ReturnType<typeof setTimeout> | null = null;
    private doubleTapTimer: ReturnType<typeof setTimeout> | null = null;

    constructor(props: object) {
        super(props);
        this.state = {
            xPercent: 0,
            yPercent: 0,
            initialX: 0,
            initialY: 0,
            screenWidth: window.innerWidth,
            screenHeight: window.innerHeight,
            touchStartTime: 0,
            lastTouchTime: 0,
            touchCount: 0,
        };
        this.handleTouchMove = throttle(this.handleTouchMove.bind(this), 50);
    }

    componentDidMount() {
        window.addEventListener('resize', this.updateWindowDimensions);
    }

    updateWindowDimensions = () => {
        this.setState({
            screenWidth: window.innerWidth,
            screenHeight: window.innerHeight
        });
    }

    handleLongPress = () => {
        console.log('Long press detected');
        api_touchpad_reposition();
        alert(i18n.Screen.Touchpad.LongPressDetect[this.context.i18n as keyof typeof i18n.Screen.Touchpad.LongPressDetect]);
    }

    handleDoubleClick = () => {
    }

    handleTripleClick = () => {
    }

    handleTouchStart = (e: React.TouchEvent) => {
        e.preventDefault();
        const touch = e.touches[0];
        const now = Date.now();
        const timeSinceLastTouch = now - this.state.lastTouchTime;

        if (timeSinceLastTouch < 1000 && this.state.touchCount) {
            this.setState(prevState => ({touchCount: prevState.touchCount + 1}));
        } else {
            this.setState({touchCount: 1});
        }

        if (this.state.touchCount === 1) {
            this.longPressTimer = setTimeout(this.handleLongPress, 1000);
        } else if (this.state.touchCount === 2) {
            if (this.longPressTimer) clearTimeout(this.longPressTimer);
            this.doubleTapTimer = setTimeout(this.handleDoubleClick, 300);
        } else if (this.state.touchCount === 3) {
            if (this.doubleTapTimer) clearTimeout(this.doubleTapTimer);
            this.handleTripleClick();
            this.setState({touchCount: 0});
        }

        this.setState({
            initialX: touch.clientX,
            initialY: touch.clientY,
            lastTouchTime: now,
        });
    }

    handleTouchMove = (e: React.TouchEvent) => {
        e.preventDefault();
        const touch = e.touches[0];
        const {initialX, initialY, screenWidth, screenHeight} = this.state;
        const shorterSide = screenWidth < screenHeight ? screenWidth : screenHeight;
        const xRelative = touch.clientX - initialX;
        const yRelative = touch.clientY - initialY;
        const xPercent = (xRelative / (shorterSide / 2)) * 100 * this.context.tPadSensitivity;
        const yPercent = (yRelative / (shorterSide / 2)) * 100 * this.context.tPadSensitivity;

        const movementDistance = Math.sqrt(xPercent * xPercent + yPercent * yPercent);
        if (movementDistance > 5) {
            if (this.longPressTimer) clearTimeout(this.longPressTimer);
        }

        this.setState({
            xPercent: xPercent.toFixed(2) as unknown as number,
            yPercent: yPercent.toFixed(2) as unknown as number,
        });

        api_touchpad(xPercent.toFixed(2), yPercent.toFixed(2));
    }

    handleTouchEnd = () => {
        this.setState({
            xPercent: 0,
            yPercent: 0,
        });
        api_touchpad('0', '0');
        if (this.longPressTimer) clearTimeout(this.longPressTimer);
    }

    render() {
        const {screenWidth, screenHeight} = this.state;
        let touchPadStyle: React.CSSProperties = {
            position: 'fixed',
            width: '100%',
            height: '100%',
            top: '60px',
            backgroundColor: 'transparent',
        };
        if (screenWidth < 280) {
            touchPadStyle.fontSize = `${(screenWidth / 280.0) * 10.0}px`;
        }
        if (screenHeight < 400) {
            touchPadStyle.top = `${400.0 / screenHeight * (61.0 - 380.0 / screenHeight * 12.0)}%`;
        }
        return (
            <>
                {this.context.buttonSW1 ?
                    <div
                        onTouchStart={this.handleTouchStart}
                        onTouchMove={this.handleTouchMove}
                        onTouchEnd={this.handleTouchEnd}
                        style={touchPadStyle}
                        id={'touchPad'}
                    >
                        <Typography style={{fontSize: '1.1rem'}}>
                            {i18n.Screen.Touchpad.TouchpadCoordinates[this.context.i18n as keyof typeof i18n.Screen.Touchpad.TouchpadCoordinates]} (
                            {parseInt(String(this.state.xPercent))}%, {parseInt(String(this.state.yPercent))}%)
                        </Typography>
                        <Typography style={{fontSize: '0.6rem'}}>
                            *{i18n.Screen.Touchpad.LongPress[this.context.i18n as keyof typeof i18n.Screen.Touchpad.LongPress]}
                        </Typography>
                    </div>
                    : null
                }
            </>
        );
    }
}

export default Touchpad;
