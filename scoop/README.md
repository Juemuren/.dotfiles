# scoop

本模块管理 Scoop 的配置、软件清单和脚本。

## 自维护的 bucket

自行维护的 Scoop bucket 是一个独立仓库，本仓库不放它的副本、符号链接或子模块。

- 仓库地址：<https://github.com/Juemuren/ScoopBucket>
- 本机位置：`<scoop_root>/buckets/local`

修改 manifest 时进入该目录对应的独立仓库编辑并提交。

下面按场景提供 recipe。

### 获取 bucket 路径

需要获取该 bucket 在本机的位置时

```sh
just scoop bucket-dir
```

### 列出 bucket 中的 manifest

需要列出该 bucket 维护的全部 manifest 时

```sh
just scoop bucket-manifests
```

### 在 bucket 中执行 git 操作

需要查看状态、拉取更新或提交 manifest 时，把 git 参数传给 recipe

```sh
just scoop bucket status
just scoop bucket pull
just scoop bucket log -5 --oneline
```

## 模块内容

- [buckets.json](buckets.json)：需要恢复的 bucket 列表
- [apps](apps)：各 bucket 需要恢复的软件清单
- [config.json](config.json)：Scoop 配置模板
- [automation](automation)：安装、记录与恢复脚本
- [scripts](scripts)：Scoop 相关的日用脚本
