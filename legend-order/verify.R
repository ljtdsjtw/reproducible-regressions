# Rscript --vanilla verify.R from this directory. Runs in its own process.
.libPaths(.Library, include.site = FALSE)
options(device = function(...) grDevices::pdf(NULL))
suppressPackageStartupMessages(library(ggplot2))
cat(R.version.string, "\n")
cat("plot core", as.character(packageVersion("ggplot2")),
    "evaluation", as.character(packageVersion("rlang")), "\n")
baseline <- readLines("frozen.R", warn = FALSE, encoding = "UTF-8")
patch <- readLines("title.patch", warn = FALSE, encoding = "UTF-8")
before <- unique(sub("^-", "", grep("^- +params\\$title <-", patch, value = TRUE)))
after <- unique(sub("^\\+", "", grep("^\\+ +params\\[", patch, value = TRUE)))
stopifnot(length(before) == 1L, length(after) == 1L, sum(baseline == before) == 4L)
fixed <- baseline
fixed[baseline == before] <- after
dat <- data.frame(x = 1:4, y = 4:1, group = rep(c("A", "B"), 2))

build_methods <- function(code) {
  ns <- asNamespace("ggplot2")
  env <- new.env(parent = ns)
  eval(parse(text = code, keep.source = FALSE), envir = env)
  list(legend = env$legend_fn, bins = env$bins_fn, bar = env$bar_fn,
       steps = env$steps_fn, train = env$train_fn)
}

run <- function(code, repaired) {
  methods <- build_methods(code)
  new_guide <- function(g, type) {
    ggproto(NULL, g, extract_params = methods[[type]], train = methods$train)
  }
  g <- new_guide(guide_legend(), "legend")
  plot <- ggplot(dat, aes(x, y, colour = group)) +
    geom_point(aes(shape = "station")) +
    scale_shape_manual(name = NULL, values = 3, guide = g)
  explicit <- plot + guides(
    shape = new_guide(guide_legend(order = 1), "legend"),
    colour = new_guide(guide_legend(order = 2), "legend")
  )
  labels <- drawn <- character()
  for (i in 1:12) {
    assign("title", paste("test", i), envir = .GlobalEnv)
    guides <- ggplot_build(plot)@plot@guides$params
    labels[i] <- paste(vapply(guides, function(x) x$aesthetic, ""), collapse = "/")
    table <- ggplotGrob(plot)
    box <- table$grobs[[which(table$layout$name == "guide-box-right")]]
    children <- box$grobs[box$layout$name == "guides"]
    stopifnot(length(children) == 2L)
    by_title <- function(x) if ("title" %in% x$layout$name) "colour" else "shape"
    drawn[i] <- paste(vapply(children, by_title, ""), collapse = "/")
    pinned <- ggplot_build(explicit)@plot@guides$params
    stopifnot(identical(unname(vapply(pinned, function(x) x$aesthetic, "")), c("shape", "colour")))
  }
  cat(if (repaired) "after" else "before", "unique orders:", unique(labels), "\n")
  stopifnot(length(unique(labels)) == if (repaired) 1L else 2L)
  stopifnot(identical(labels, drawn))
  if (!repaired) cat("Example inputs: test", which(labels != labels[1])[1], "differs from test 1\n")
  cases <- list(
    legend = list(guide_legend, scale_colour_continuous),
    bins = list(guide_bins, scale_colour_binned),
    bar = list(guide_colourbar, scale_colour_continuous),
    steps = list(guide_coloursteps, scale_colour_binned)
  )
  for (kind in names(cases)) {
    guide <- new_guide(cases[[kind]][[1]](), kind)
    for (label in list(NULL, "温度", "", expression(alpha))) {
      p <- ggplot(dat, aes(x, y, colour = x)) + geom_point() +
        cases[[kind]][[2]](name = label, guide = guide)
      params <- ggplot_build(p)@plot@guides$params[[1]]
      stopifnot(("title" %in% names(params)) == (repaired || !is.null(label)))
      stopifnot(identical(params[["title"]], label))
    }
  }
  rm("title", envir = .GlobalEnv)
}
run(baseline, FALSE)
run(fixed, TRUE)
cat("All four guide types passed.\n")
