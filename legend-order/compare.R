# The before/after processes supplied complete gtables, including their own guide boxes.
.libPaths(c(normalizePath("after"), .Library), include.site = FALSE)
suppressPackageStartupMessages(library(ggplot2))
library(grid)
before <- read.csv("before.csv", stringsAsFactors = FALSE)
after <- read.csv("after.csv", stringsAsFactors = FALSE)
stopifnot(identical(before$title, after$title), nrow(before) == 12,
          length(unique(before$order)) == 2L, length(unique(after$order)) == 1L)
i <- c(1L, which(before$order != before$order[1])[1])
write.csv(rbind(before, after), "results.csv", row.names = FALSE)
W <- 1800
H <- 1260
ragg::agg_png("comparison.png", W, H, res = 144, background = "#F6F8FA")
grid.newpage()
font <- if (Sys.info()[["sysname"]] == "Darwin") "Hiragino Sans GB" else "sans"
ink <- "#142B3B"
muted <- "#536877"
cols <- c("#A84925", "#007567")
paper <- "#FFFFFF"
box <- function(x, y, w, h, fill) {
  grid.rect(x/W, 1-y/H, width = w/W, height = h/H, just = c("left","top"),
            gp = gpar(fill = fill, col = NA))
}
txt <- function(x,y,s,size,colour = ink,bold = FALSE, family = font, align = "left") {
  grid.text(s, x/W, 1-y/H, just = c(align,"centre"),
            gp = gpar(fontsize = size, fontfamily = family, col = colour,
                      fontface = if (bold) "bold" else "plain"))
}
txt(68, 69, "同一张图，图例为什么换了位置？", 26, bold = TRUE)
txt(68, 137, "数据和绘图代码保持不变，只改 R 工作区中名为 title 的变量。看每幅图右侧的灰色图例区。", 14, muted)
txt(1732, 71, paste("R", getRversion(), "  /   绘图库", packageVersion("ggplot2")),
    13, muted, TRUE, font, "right")
order_text <- function(x) if (x == "shape/colour") "样本在上" else "分组在上"
for (j in 1:2) {
  left <- c(68, 918)[j]
  group <- if (j == 1) before else after
  box(left, 193, 814, 6, cols[j])
  txt(left, 239, c("修复前", "修复后")[j], 19, cols[j], TRUE)
  txt(left + 814, 240, c("12 次绘图出现 2 种排列", "12 次绘图均为同一排列")[j], 13, muted, FALSE, font, "right")
  for (row in 1:2) {
    top <- c(281, 711)[row]
    idx <- i[row]
    box(left, top, 814, 407, paper)
    txt(left+28, top+40, paste0('title = "', group$title[idx], '"'), 14, ink, FALSE, "mono")
    txt(left+785, top+40, order_text(group$order[idx]), 14, cols[j], TRUE, font, "right")
    box(left+26, top+73, 762, 2, "#EBEFF2")
    gt <- readRDS(paste0(c("before", "after")[j], idx, ".rds"))
    pushViewport(viewport(x = (left+407)/W, y = 1-(top+238)/H,
                          width = 780/W, height = 322/H, clip = "on"))
    grid.draw(gt)
    popViewport()
  }
}
txt(68, 1172, "两行取自 12 次测试。修复后，工作区变量不再影响无标题图例的位置。", 14, ink, TRUE)
txt(68, 1221, "三角形代表样本，颜色区分 A、B 两组。需要固定论文中的排列时，可直接为每个图例指定 order。", 12, muted)
invisible(dev.off())
cat("Shown:", paste(before$title[i], collapse = ", "), "\n")
