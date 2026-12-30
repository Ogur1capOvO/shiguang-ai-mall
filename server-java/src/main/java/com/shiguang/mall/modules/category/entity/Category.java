package com.shiguang.mall.modules.category.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("sp_category")
public class Category {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String name;

    /** 图标文字（1 个字） */
    @TableField("icon_text")
    private String iconText;

    /** 色板 c1~c6 */
    private String color;

    @TableField("sort_no")
    private Integer sortNo;

    private Boolean enabled;

    @TableField("created_at")
    private LocalDateTime createdAt;

    @TableField("updated_at")
    private LocalDateTime updatedAt;
}
