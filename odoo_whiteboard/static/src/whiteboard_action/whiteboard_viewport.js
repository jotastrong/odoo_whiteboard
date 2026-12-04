/** @odoo-module **/

/*
 * View helpers for the whiteboard canvas: zoom steps, fitting the content and
 * the area to export. The view (zoom and pan) is never saved with the board.
 */

export const ZOOM_MIN = 0.1;
export const ZOOM_MAX = 4;
export const ZOOM_STEPS = [0.1, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4];
export const FIT_MARGIN = 40;

/**
 * Largest export canvas we try to produce: browsers refuse bigger ones
 * (iOS Safari ~16.7 MP; Chromium ~32 767 px per side).
 */
export const EXPORT_MAX_PIXELS = 16 * 1024 * 1024;
export const EXPORT_MAX_SIDE = 16384;

const EPSILON = 0.001;

export function clampZoom(zoom) {
    return Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, zoom));
}

export function nextZoomStep(zoom) {
    return ZOOM_STEPS.find((step) => step > zoom + EPSILON) ?? ZOOM_MAX;
}

export function previousZoomStep(zoom) {
    return [...ZOOM_STEPS].reverse().find((step) => step < zoom - EPSILON) ?? ZOOM_MIN;
}

/** Bounding box of all objects in board coordinates, or null when empty. */
export function contentBounds(canvas) {
    let bounds = null;

    for (const object of canvas.getObjects()) {
        const rect = object.getBoundingRect(true, true);

        if (![rect.left, rect.top, rect.width, rect.height].every(Number.isFinite)) {
            continue;
        }

        const right = rect.left + rect.width;
        const bottom = rect.top + rect.height;

        bounds = bounds
            ? {
                left: Math.min(bounds.left, rect.left),
                top: Math.min(bounds.top, rect.top),
                right: Math.max(bounds.right, right),
                bottom: Math.max(bounds.bottom, bottom),
            }
            : { left: rect.left, top: rect.top, right, bottom };
    }

    return bounds && {
        left: bounds.left,
        top: bounds.top,
        width: bounds.right - bounds.left,
        height: bounds.bottom - bounds.top,
    };
}

/**
 * Area to export: the canvas area at 100 % (what was exported before zoom
 * existed) grown to include every object.
 */
export function exportBounds(canvas) {
    const base = { left: 0, top: 0, right: canvas.getWidth(), bottom: canvas.getHeight() };
    const content = contentBounds(canvas);

    if (content) {
        base.left = Math.min(base.left, Math.floor(content.left));
        base.top = Math.min(base.top, Math.floor(content.top));
        base.right = Math.max(base.right, Math.ceil(content.left + content.width));
        base.bottom = Math.max(base.bottom, Math.ceil(content.top + content.height));
    }

    return {
        left: base.left,
        top: base.top,
        width: base.right - base.left,
        height: base.bottom - base.top,
    };
}

/** Viewport transform that shows ``bounds`` centred, never above 100 %. */
export function fitTransform(bounds, width, height, margin = FIT_MARGIN) {
    if (!bounds || bounds.width <= 0 || bounds.height <= 0) {
        return [1, 0, 0, 1, 0, 0];
    }

    const zoom = clampZoom(Math.min(
        1,
        (width - 2 * margin) / bounds.width,
        (height - 2 * margin) / bounds.height,
    ));

    return [
        zoom, 0, 0, zoom,
        (width - bounds.width * zoom) / 2 - bounds.left * zoom,
        (height - bounds.height * zoom) / 2 - bounds.top * zoom,
    ];
}

/** Multiplier that keeps an export of ``bounds`` within the browser limits. */
export function exportMultiplier(
    bounds, wanted = 1, maxPixels = EXPORT_MAX_PIXELS, maxSide = EXPORT_MAX_SIDE,
) {
    const pixels = bounds.width * bounds.height * wanted * wanted;
    return Math.min(
        wanted,
        pixels > maxPixels ? wanted * Math.sqrt(maxPixels / pixels) : wanted,
        maxSide / bounds.width,
        maxSide / bounds.height,
    );
}
