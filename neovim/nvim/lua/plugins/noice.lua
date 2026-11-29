return {
  {
    "folke/noice.nvim",
    opts = function(_, opts)
      table.insert(opts.routes, {
        view = "split",
        opts = { enter = true },
        filter = {
          event = "msg_show",
          kind = { "shell_out", "shell_err" },
        },
      })
    end,
  },
}
