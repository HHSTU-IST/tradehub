package model

type Category struct {
	ID   int64  `gorm:"column:id;primaryKey"`
	Name string `gorm:"column:name"`
	Slug string `gorm:"column:slug"`
}

func (Category) TableName() string { return "shop_category" }

// Time columns use the storage text format ("2006-01-02 15:04:05.999999",
// UTC, no offset); writing time.Time would store a foreign format.
type Product struct {
	ID          int64   `gorm:"column:id;primaryKey"`
	CategoryID  int64   `gorm:"column:category_id"`
	Name        string  `gorm:"column:name"`
	Slug        string  `gorm:"column:slug"`
	Image       string  `gorm:"column:image"`
	Description string  `gorm:"column:description"`
	Price       float64 `gorm:"column:price"`
	Available   bool    `gorm:"column:available"`
	Created     string  `gorm:"column:created"`
	Updated     string  `gorm:"column:updated"`
}

func (Product) TableName() string { return "shop_product" }

type ProductComment struct {
	ID         int64  `gorm:"column:id;primaryKey"`
	ProductID  int64  `gorm:"column:product_id"`
	AuthorName string `gorm:"column:author_name"`
	Rating     int    `gorm:"column:rating"`
	Content    string `gorm:"column:content"`
	IsPublic   bool   `gorm:"column:is_public"`
	Created    string `gorm:"column:created"`
	Updated    string `gorm:"column:updated"`
}

func (ProductComment) TableName() string { return "shop_productcomment" }
