// Litematic Render | RSEGordon / Mcoo
package io.github.rsegordon.litematic_render;

import com.mojang.blaze3d.opengl.GlTexture;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.pigicial.wikirenderer.render.export.CropData;
import org.lwjgl.opengl.GL11C;
import org.lwjgl.opengl.GL21C;

import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.awt.image.DataBufferByte;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** One optional depth read per actual capture. No extra render or public images. */
public final class DepthEdges {
    private static int side;
    private static volatile float[] pixels;
    private static volatile CropData crop;
    private static float blockDepth;
    private static boolean oblique;

    static void arm(int size, boolean diagonal) {
        side = size;
        pixels = null;
        crop = null;
        oblique = diagonal;
    }

    public static void read(RenderTarget target, float unitsPerBlock) {
        if (side == 0 || target.width != side || target.height != side || unitsPerBlock <= 0
                || !(target.getDepthTexture() instanceof GlTexture depth)) return;
        // Probes can leave a 128-pixel pack stride. Restore the exact client
        // state even if the transfer fails. Never overwrite a bound pack buffer.
        int stride = GL11C.glGetInteger(GL11C.GL_PACK_ROW_LENGTH);
        if (GL11C.glGetInteger(GL21C.GL_PIXEL_PACK_BUFFER_BINDING) != 0
                || GL11C.glGetInteger(GL11C.GL_PACK_SKIP_PIXELS) != 0
                || GL11C.glGetInteger(GL11C.GL_PACK_SKIP_ROWS) != 0) return;
        int previous = GL11C.glGetInteger(GL11C.GL_TEXTURE_BINDING_2D);
        try {
            float[] image = new float[side*side];
            GL11C.glPixelStorei(GL11C.GL_PACK_ROW_LENGTH, 0);
            GL11C.glBindTexture(GL11C.GL_TEXTURE_2D, depth.glId());
            GL11C.glGetTexImage(GL11C.GL_TEXTURE_2D, 0, GL11C.GL_DEPTH_COMPONENT, GL11C.GL_FLOAT, image);
            blockDepth = unitsPerBlock;
            pixels = image;
        } catch (RuntimeException e) {
            System.out.println("LRS_DEPTH_SKIP " + e);
        } finally {
            GL11C.glBindTexture(GL11C.GL_TEXTURE_2D, previous);
            GL11C.glPixelStorei(GL11C.GL_PACK_ROW_LENGTH, stride);
        }
    }

    public static void cropped(CropData bounds) {
        if (pixels != null) crop = bounds;
    }

    static void save(Path folder, String name, int w, int h) {
        float[] z = pixels;
        CropData c = crop;
        int n = side;
        side = 0;
        pixels = null;
        crop = null;
        if (z == null || c == null || c.maxX()-c.minX()+1 != w || c.maxY()-c.minY()+1 != h
                || c.minX() < 0 || c.minY() < 0 || c.maxX() >= n || c.maxY() >= n) return;
        // Adjacent pixels on the same inclined face already have a depth slope.
        // WikiRenderer uses reversed depth with zero clear, and flips rows on export.
        float pitch = SparseVolume.viewScale*n*.5f;
        float step = blockDepth*Math.max(.08f, (oblique ? 2.1f : .1f)/pitch);
        BufferedImage result = new BufferedImage(w, h, BufferedImage.TYPE_BYTE_GRAY);
        byte[] out = ((DataBufferByte) result.getRaster().getDataBuffer()).getData();
        int edges = 0;
        for (int y=0; y<h; y++) {
            int row = (n-1-y-c.minY())*n + c.minX();
            for (int x=0; x<w; x++) {
                int i = row+x, j = y*w+x;
                if (z[i] <= 0) continue;
                if (x > 0 && z[i-1] > 0 && Math.abs(z[i]-z[i-1]) > step) {
                    out[j] = out[j-1] = (byte) 255;
                    edges++;
                }
                if (y > 0 && z[i+n] > 0 && Math.abs(z[i]-z[i+n]) > step) {
                    out[j] = out[j-w] = (byte) 255;
                    edges++;
                }
            }
        }
        try {
            Files.createDirectories(folder);
            String key = name.endsWith("_fix") ? name.substring(0, name.length()-4) : name;
            ImageIO.write(result, "png", folder.resolve(key+".png").toFile());
            System.out.println("LRS_DEPTH " + key + " edges=" + edges);
        } catch (IOException e) {
            System.out.println("LRS_DEPTH_SKIP " + e);
        }
    }
}
