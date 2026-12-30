package com.shiguang.mall.bootstrap;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.shiguang.mall.modules.category.entity.Category;
import com.shiguang.mall.modules.category.mapper.CategoryMapper;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.entity.ProductImage;
import com.shiguang.mall.modules.product.entity.ProductSpec;
import com.shiguang.mall.modules.product.entity.Sku;
import com.shiguang.mall.modules.product.mapper.ProductImageMapper;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import com.shiguang.mall.modules.product.mapper.ProductSpecMapper;
import com.shiguang.mall.modules.product.mapper.SkuMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 演示商品/分类种子数据（表里已有数据就跳过）
 * 结构与前端原有的 mock 数据保持一致，保证前端观感不变
 *
 * 规格写法："颜色:雾黑,象牙白"、"版本:标准版,降噪 Pro+100"（+100 表示相对基础价加价）
 */
@Slf4j
@Component
@Order(2)
@RequiredArgsConstructor
@ConditionalOnProperty(name = "mall.seed.enabled", havingValue = "true", matchIfMissing = true)
public class ProductSeeder implements ApplicationRunner {

    private static final Pattern DELTA = Pattern.compile("^(.*?)\\+(\\d+(?:\\.\\d+)?)$");

    private final CategoryMapper categoryMapper;
    private final ProductMapper productMapper;
    private final ProductImageMapper imageMapper;
    private final ProductSpecMapper specMapper;
    private final SkuMapper skuMapper;
    private final ObjectMapper objectMapper;

    /** 分类：名称、图标文字、色板 */
    private static final String[][] CATEGORIES = {
            {"新品首发", "新", "c1"},
            {"数码电子", "数", "c2"},
            {"潮流服饰", "服", "c3"},
            {"品质家居", "家", "c4"},
            {"美食生鲜", "食", "c5"},
            {"礼品精选", "礼", "c6"}
    };

    /** 商品：sku、名称、副标题、品牌、分类、售价、市场价、库存、销量、角标、图片名、是否下架、规格 */
    private static final Object[][] PRODUCTS = {
            {"DG-2026-001", "无线蓝牙耳机 · 雾黑", "主动降噪 · 蓝牙5.3 · 长续航30小时 · 高保真音质 · 触控操作", "拾光", "数码电子", 299, 399, 1286, 3420, "热卖", "headphone", false, new String[]{"颜色:雾黑,象牙白,珊瑚橙", "版本:标准版,降噪 Pro+100"}},
            {"DG-2026-002", "智能运动手表", "GPS 双频定位 · 15 天续航 · 100+ 运动模式", "云感", "数码电子", 899, 1099, 640, 1880, "新品", "watch", false, new String[]{"颜色:星空黑,云雾灰"}},
            {"FS-2026-018", "白色缓震跑鞋", "轻量回弹中底 · 透气网面 · 日常通勤", "拾光", "潮流服饰", 459, 569, 420, 1024, null, "shoes", false, new String[]{"尺码:39,40,41,42,43"}},
            {"FS-2026-021", "针织羊毛围巾", "100% 美利奴羊毛 · 亲肤不扎", "拾光", "潮流服饰", 159, 199, 85, 1208, null, "scarf", false, new String[]{"颜色:米白,雾蓝,浅豆沙"}},
            {"JJ-2026-007", "手冲咖啡器具套装", "滤杯 + 分享壶 + 手冲壶 · 入门友好", "未知", "品质家居", 199, 259, 320, 864, "特价", "coffee", false, new String[]{"规格:单人份,双人份"}},
            {"JJ-2026-011", "莫兰迪保温杯", "316 不锈钢 · 12 小时保温", "拾光", "品质家居", 129, 169, 0, 1120, null, "bottle", false, new String[]{"颜色:雾蓝,奶白,豆沙"}},
            {"DG-2026-009", "便携蓝牙音箱", "IPX7 防水 · 360° 环绕声", "声动", "数码电子", 249, 329, 560, 760, null, "speaker", false, new String[]{"颜色:橙色,岩灰"}},
            {"SP-2026-015", "手工巧克力礼盒", "比利时黑巧 · 混合口味 · 送礼佳选", "未知", "美食生鲜", 169, 219, 210, 645, null, "chocolate", true, new String[]{"口味:混合装,纯黑巧,牛奶巧"}},
            {"DG-2026-010", "真无线耳机 青春版", "轻巧入耳 · 双麦克风通话降噪", "拾光", "数码电子", 199, 249, 860, 1520, "特价", "headphone", false, new String[]{"颜色:雾黑,象牙白"}},
            {"DG-2026-011", "降噪耳机 Lite", "混合主动降噪 · 通透模式", "声动", "数码电子", 399, 499, 260, 930, null, "headphone", false, new String[]{"颜色:雾黑,雾蓝"}},
            {"FS-2026-030", "羊绒混纺大衣", "10% 羊绒 · 立体剪裁", "拾光", "潮流服饰", 899, 1099, 60, 320, "新品", "scarf", false, new String[]{"尺码:S,M,L"}},
            {"FS-2026-031", "纯棉基础 T 恤", "260g 重磅纯棉 · 不变形", "未知", "潮流服饰", 89, 129, 1200, 2400, null, "shoes", false, new String[]{"尺码:S,M,L,XL"}},
            {"JJ-2026-020", "香薰蜡烛礼盒", "大豆蜡 · 无烟少耗", "未知", "品质家居", 269, 329, 180, 410, null, "coffee", false, new String[]{"香型:雪松,白茶"}},
            {"JJ-2026-021", "陶瓷马克杯", "哑光釉面 · 微波炉可用", "拾光", "品质家居", 69, 99, 900, 1800, null, "bottle", false, new String[]{"颜色:奶白,雾蓝"}},
            {"SP-2026-030", "挂耳咖啡 24 包", "中度烘焙 · 独立锁鲜", "未知", "美食生鲜", 99, 139, 520, 2100, "热卖", "coffee", false, new String[]{"口味:拼配,单品"}},
            {"SP-2026-031", "坚果礼盒 8 件装", "每日一小袋 · 混合坚果", "未知", "美食生鲜", 199, 259, 40, 520, null, "chocolate", false, new String[]{"规格:8 件装,12 件装"}}
    };

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        Long categoryCount = categoryMapper.selectCount(Wrappers.emptyWrapper());
        if (categoryCount == null || categoryCount == 0) {
            seedCategories();
            log.info("[seed] 已种入 {} 个分类", CATEGORIES.length);
        }
        Long productCount = productMapper.selectCount(Wrappers.emptyWrapper());
        if (productCount != null && productCount > 0) {
            log.info("[seed] 商品表已有 {} 条数据，跳过种子", productCount);
            return;
        }
        seedProducts();
        log.info("[seed] 已种入 {} 件商品（含图集/规格/SKU）", PRODUCTS.length);
    }

    private void seedCategories() {
        int sort = 1;
        for (String[] row : CATEGORIES) {
            Category category = new Category();
            category.setName(row[0]);
            category.setIconText(row[1]);
            category.setColor(row[2]);
            category.setSortNo(sort++);
            category.setEnabled(true);
            categoryMapper.insert(category);
        }
    }

    private void seedProducts() {
        Map<String, Long> categoryIds = new LinkedHashMap<>();
        categoryMapper.selectList(Wrappers.<Category>lambdaQuery())
                .forEach(c -> categoryIds.put(c.getName(), c.getId()));

        for (Object[] row : PRODUCTS) {
            String sku = (String) row[0];
            String name = (String) row[1];
            String subtitle = (String) row[2];
            String brand = (String) row[3];
            String categoryName = (String) row[4];
            BigDecimal price = BigDecimal.valueOf(((Number) row[5]).longValue());
            BigDecimal marketPrice = BigDecimal.valueOf(((Number) row[6]).longValue());
            int stock = ((Number) row[7]).intValue();
            int sales = ((Number) row[8]).intValue();
            String tags = (String) row[9];
            String image = (String) row[10];
            boolean offShelf = (Boolean) row[11];
            String[] specDefs = (String[]) row[12];

            Product product = new Product();
            product.setSku(sku);
            product.setName(name);
            product.setSubtitle(subtitle);
            product.setBrand(brand);
            product.setCategoryId(categoryIds.getOrDefault(categoryName, 1L));
            product.setPrice(price);
            product.setMarketPrice(marketPrice);
            product.setStock(stock);
            product.setSales(sales);
            product.setOffShelf(offShelf);
            product.setTags(tags);
            product.setServices("正品保障,7 天无理由退货");
            product.setDescription(name + "，拾光市集甄选商品。");
            productMapper.insert(product);

            // 图集：设计稿详情页 4 张缩略图，这里用同一张图占位
            for (int i = 0; i < 4; i++) {
                ProductImage image1 = new ProductImage();
                image1.setProductId(product.getId());
                image1.setUrl("/images/" + image + ".jpg");
                image1.setSortNo(i);
                imageMapper.insert(image1);
            }

            // 规格属性
            List<String> specNames = new ArrayList<>();
            List<List<String>> specValues = new ArrayList<>();
            List<List<BigDecimal>> specDeltas = new ArrayList<>();
            int specSort = 0;
            for (String def : specDefs) {
                String[] parts = def.split(":", 2);
                String specName = parts[0].trim();
                List<String> labels = new ArrayList<>();
                List<BigDecimal> deltas = new ArrayList<>();
                for (String raw : parts[1].split(",")) {
                    String value = raw.trim();
                    BigDecimal delta = BigDecimal.ZERO;
                    Matcher matcher = DELTA.matcher(value);
                    if (matcher.matches()) {
                        value = matcher.group(1).trim();
                        delta = new BigDecimal(matcher.group(2));
                    }
                    labels.add(value);
                    deltas.add(delta);
                }
                specNames.add(specName);
                specValues.add(labels);
                specDeltas.add(deltas);

                ProductSpec spec = new ProductSpec();
                spec.setProductId(product.getId());
                spec.setName(specName);
                spec.setValuesJson(writeValues(labels, deltas));
                spec.setSortNo(specSort++);
                specMapper.insert(spec);
            }

            // SKU：规格笛卡尔积，库存平均分配（余数给第一个组合）
            List<Map<String, String>> combos = cartesian(specNames, specValues);
            int comboCount = Math.max(1, combos.size());
            int base = stock / comboCount;
            int remainder = stock % comboCount;
            for (int i = 0; i < comboCount; i++) {
                Map<String, String> combo = combos.isEmpty() ? Map.of() : combos.get(i);
                BigDecimal skuPrice = price;
                for (int s = 0; s < specNames.size(); s++) {
                    String selected = combo.get(specNames.get(s));
                    int idx = specValues.get(s).indexOf(selected);
                    if (idx >= 0) {
                        skuPrice = skuPrice.add(specDeltas.get(s).get(idx));
                    }
                }
                Sku skuEntity = new Sku();
                skuEntity.setProductId(product.getId());
                skuEntity.setSpecKey(combo.isEmpty() ? "默认" : combo.entrySet().stream()
                        .sorted(Map.Entry.comparingByKey())
                        .map(e -> e.getKey() + "=" + e.getValue())
                        .reduce((a, b) -> a + ";" + b).orElse("默认"));
                skuEntity.setPrice(skuPrice);
                skuEntity.setStock(base + (i == 0 ? remainder : 0));
                skuEntity.setEnabled(true);
                skuMapper.insert(skuEntity);
            }
        }
    }

    private String writeValues(List<String> labels, List<BigDecimal> deltas) {
        List<Map<String, Object>> values = new ArrayList<>();
        for (int i = 0; i < labels.size(); i++) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("label", labels.get(i));
            item.put("delta", deltas.get(i).intValue());
            values.add(item);
        }
        try {
            return objectMapper.writeValueAsString(values);
        } catch (Exception e) {
            return "[]";
        }
    }

    private List<Map<String, String>> cartesian(List<String> names, List<List<String>> values) {
        List<Map<String, String>> result = new ArrayList<>();
        if (names.isEmpty()) {
            return result;
        }
        result.add(new LinkedHashMap<>());
        for (int i = 0; i < names.size(); i++) {
            List<Map<String, String>> next = new ArrayList<>();
            for (Map<String, String> partial : result) {
                for (String value : values.get(i)) {
                    Map<String, String> copy = new LinkedHashMap<>(partial);
                    copy.put(names.get(i), value);
                    next.add(copy);
                }
            }
            result = next;
        }
        return result;
    }
}
