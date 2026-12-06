package org.droidipelago.companion;

import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.drawable.Drawable;

/**
 * The add-a-game tab's icon: a thin circle with a smaller, bolder plus in it, drawn in the middle of the tab
 * (the font's ⊕ draws the plus as wide as the circle).
 */
final class AddIcon extends Drawable {
    private final Paint ring = new Paint(Paint.ANTI_ALIAS_FLAG), plus = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float size;

    /** @param size the circle's diameter in pixels */
    AddIcon(float size) {
        this.size = size;
        ring.setStyle(Paint.Style.STROKE);
        ring.setStrokeWidth(size * 0.07f);
        plus.setStyle(Paint.Style.STROKE);
        plus.setStrokeWidth(size * 0.14f);
        plus.setStrokeCap(Paint.Cap.ROUND);
    }

    void setColor(int color) {
        ring.setColor(color);
        plus.setColor(color);
        invalidateSelf();
    }

    @Override
    public void draw(Canvas c) {
        float x = getBounds().exactCenterX(), y = getBounds().exactCenterY();
        float r = (size - ring.getStrokeWidth()) / 2, arm = size * 0.19f;
        c.drawCircle(x, y, r, ring);
        c.drawLine(x - arm, y, x + arm, y, plus);
        c.drawLine(x, y - arm, x, y + arm, plus);
    }

    @Override
    public void setAlpha(int alpha) {
        ring.setAlpha(alpha);
        plus.setAlpha(alpha);
    }

    @Override
    public void setColorFilter(ColorFilter filter) {
        ring.setColorFilter(filter);
        plus.setColorFilter(filter);
    }

    @Override
    public int getOpacity() {
        return PixelFormat.TRANSLUCENT;
    }
}
