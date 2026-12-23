# 分享文本样例（可直接用于 `vault.py parse` 测试）

## 小红书（完整链接）

```text
毕设展板秃头自救指南：熬夜改稿 50 次总结 - 小红书
https://www.xiaohongshu.com/explore/67bb1936000000002602c2e3?xsec_token=ABxxxx
```

```bash
python scripts/vault.py parse "毕设展板秃头自救指南：熬夜改稿 50 次总结 - 小红书
https://www.xiaohongshu.com/explore/67bb1936000000002602c2e3?xsec_token=ABxxxx"
```

## 小红书（短链，解析不到 ID）

```text
【10 组莫兰迪配色，直接抄】 - 小红书
http://xhslink.com/a/xxxxx
```

> 短链：`pid` 为空，先打开一次拿到完整 `/explore/` 链接再入库。

## 抖音

```text
7.43 复制打开抖音，看看【口播阿凯的作品】3 个开头钩子模板
https://www.douyin.com/video/7300000000000000001
```

## B站

```text
【教程】Figma 自动布局 20 分钟上手
https://www.bilibili.com/video/BV1xx411c7mD
```
