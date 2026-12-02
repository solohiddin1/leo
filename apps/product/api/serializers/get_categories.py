from rest_framework import serializers

from apps.product.models import Category, SubCategory


class ChildSubCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SubCategory
        fields = ["id", "name_uz", "name_ru", "category", "parent", "image", "image_compressed"]


class SubCategorySerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()

    class Meta:
        model = SubCategory
        fields = ["id", "name_uz", "name_ru", "category", "parent", "image", "image_compressed", "children"]

    def get_children(self, obj) -> list[dict]:
        children_qs = obj.subcategory_set.all()
        return ChildSubCategorySerializer(children_qs, many=True, context=self.context).data


class CategorySerializer(serializers.ModelSerializer):
    subcategories = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name_uz", "name_ru", "image", "image_compressed", "subcategories"]

    def get_subcategories(self, obj) -> list[dict]:
        top_level = [sub for sub in obj.subcategories.all() if sub.parent_id is None]
        return SubCategorySerializer(top_level, many=True, context=self.context).data


class SubCategoryDetailSerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()

    class Meta:
        model = SubCategory
        fields = ["id", "name_uz", "name_ru", "category", "parent", "image", "image_compressed", "product_count", "children"]

    def get_product_count(self, obj) -> int:
        return obj.product_category.count()

    def get_children(self, obj) -> list[dict]:
        children_qs = obj.subcategory_set.all()
        return ChildSubCategorySerializer(children_qs, many=True, context=self.context).data
