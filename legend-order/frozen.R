# Source 58993d85fff07dcd5683647cf1575ab4b0ceb6f4, MIT. See LICENSE.upstream.
# R/guide-legend.R L192–198
legend_fn <- function(scale, params, title = waiver(), ...) {
    params$title <- scale$make_title(params$title, scale$name, title)
    if (isTRUE(params$reverse %||% FALSE)) {
      params$key <- params$key[nrow(params$key):1, , drop = FALSE]
    }
    params
  }

# R/guide-bins.R L199–246
bins_fn <- function(
    scale,
    params,
    title = waiver(),
    direction = NULL,
    ...
  ) {
    show.limits <- params$show.limits %||% scale$show.limits %||% FALSE

    if (
      show.limits &&
        (is.character(scale$labels) || is.numeric(scale$labels))
    ) {
      cli::cli_warn(c(
        paste0(
          "{.arg show.limits} is ignored when {.arg labels} are given as a ",
          "character vector."
        ),
        "i" = paste0(
          "Either add the limits to {.arg breaks} or provide a function for ",
          "{.arg labels}."
        )
      ))
      show.limits <- FALSE
    }
    show.limits <- rep(show.limits, length.out = 2)

    key <- params$key
    show <- key$.show[c(1, nrow(key))]
    show.limits <- ifelse(is.na(show), show.limits, show)
    key$.show <- NULL
    params$show.limits <- show.limits

    if (params$reverse) {
      ord <- seq_len(nrow(key))
      key <- vec_slice(key, rev(ord))
      # Put NA back in the trailing position
      key[params$aesthetic] <- vec_slice(
        key[params$aesthetic],
        c(ord[-1], ord[1])
      )
      key$.value <- 1 - key$.value
    }

    params$title <- scale$make_title(params$title, scale$name, title)
    params$key <- key
    params
  }

# R/guide-colorbar.R L269–279
bar_fn <- function(scale, params, title = waiver(), ...) {
    params$title <- scale$make_title(params$title, scale$name, title)
    limits <- params$decor$value[c(1L, nrow(params$decor))]
    to <- switch(
      params$display,
      gradient = c(0, 1),
      c(0.5, params$nbin - 0.5) / params$nbin
    )
    params$key$.value <- rescale(params$key$.value, to = to, from = limits)
    params
  }

# R/guide-colorsteps.R L166–221
steps_fn <- function(
    scale,
    params,
    direction = "vertical",
    title = waiver(),
    ...
  ) {
    show.limits <- params$show.limits %||% scale$show.limits %||% FALSE

    if (
      show.limits &&
        (is.character(scale$labels) || is.numeric(scale$labels))
    ) {
      cli::cli_warn(c(
        paste0(
          "{.arg show.limits} is ignored when {.arg labels} are given as a ",
          "character vector."
        ),
        "i" = paste0(
          "Either add the limits to {.arg breaks} or provide a function for ",
          "{.arg labels}."
        )
      ))
      show.limits <- FALSE
    }

    if (show.limits) {
      key <- params$key
      limits <- attr(key, "parsed", exact = TRUE)$limits %||% scale$get_limits()
      key <- key[c(NA, seq_len(nrow(key)), NA), , drop = FALSE]
      n <- nrow(key)
      key$.value[c(1, n)] <- range(params$decor$min, params$decor$max)
      key$.label[c(1, n)] <- scale$get_labels(limits)
      if (key$.value[1] == key$.value[2]) {
        key <- vec_slice(key, -1)
        n <- n - 1
      }
      if (key$.value[n - 1] == key$.value[n]) {
        key <- vec_slice(key, -n)
      }
      params$key <- key
    }

    params$title <- scale$make_title(params$title, scale$name, title)

    limits <- c(params$decor$min[1], params$decor$max[nrow(params$decor)])
    if (isTRUE(params$reverse)) {
      limits <- rev(limits)
    }
    params$key$.value <- rescale(params$key$.value, from = limits)
    params$decor$min <- rescale(params$decor$min, from = limits)
    params$decor$max <- rescale(params$decor$max, from = limits)
    params$key <-
      vec_slice(params$key, !is.na(oob_censor_any(params$key$.value)))
    params
  }

# R/guide-.R L233–249
train_fn <- function(self, params = self$params, scale, aesthetic = NULL, ...) {
    params$aesthetic <- aesthetic %||% scale$aesthetics[1]
    params$key <- inject(self$extract_key(scale, !!!params))
    if (is.null(params$key)) {
      return(NULL)
    }
    params$decor <- inject(self$extract_decor(scale, !!!params))
    params <- self$extract_params(scale, params, ...)
    # Make hash
    # TODO: Maybe we only need the hash on demand during merging?
    params$hash <- hash(lapply(
      unname(self$hashables),
      eval_tidy,
      data = params
    ))
    params
  }
