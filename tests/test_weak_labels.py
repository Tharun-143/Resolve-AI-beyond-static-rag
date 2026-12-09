import unittest

from resolve_ai.weak_labels import suggest_eligibility, suggest_hazard


class WeakLabelTests(unittest.TestCase):
    def test_handset_accessory_and_internal_battery_are_distinct(self):
        self.assertEqual(suggest_eligibility({"Product Description": "iPhone 15 Pro Max",
                                              "Product Type": "Telephones or Telephone Accessories"})[0], "yes")
        self.assertEqual(suggest_eligibility({"Product Description": "iPhone 15 charger",
                                              "Product Type": "Battery Chargers/Adapters"})[0], "no")
        self.assertEqual(suggest_eligibility({"Product Description": "internal battery in phone",
                                              "Product Type": "Batteries"})[0], "uncertain")
        self.assertEqual(suggest_eligibility({"Product Description": "Toy cell phone for children",
                                              "Product Type": "Pretend Electronics"})[0], "no")
        self.assertEqual(suggest_eligibility({"Product Description": "Samsung Galaxy S4 and charger it came with",
                                              "Product Type": "Telephones or Telephone Accessories"})[0], "uncertain")
        self.assertEqual(suggest_eligibility({"Product Description": "Cell phone",
                                              "Product Type": "Telephones or Telephone Accessories"})[0], "uncertain")
        self.assertEqual(suggest_eligibility({"Product Description": "Jitterbug Flip 2 cellular phone",
                                              "Product Type": "Telephones or Telephone Accessories"})[0], "no")
        self.assertEqual(suggest_eligibility({"Product Description": "Lightning charging cables for iPhone and iPads",
                                              "Product Type": "Computers"})[0], "no")
        self.assertEqual(suggest_eligibility({"Product Description": "Fitbit Blaze with smartphone notifications",
                                              "Product Type": "Personal Fitness/Activity Trackers"})[0], "no")
        self.assertEqual(suggest_eligibility({"Product Description": "Insignia LED HDTV with smartphone connectivity",
                                              "Product Type": "Televisions"})[0], "no")
        self.assertEqual(suggest_eligibility({"Product Description": "Samsung Galaxy S21FE 5G",
                                              "Product Type": "Telephones or Telephone Accessories"})[0], "yes")
        self.assertEqual(suggest_eligibility({"Product Description": "Samsung Z Fold 7",
                                              "Product Type": "Telephones or Telephone Accessories"})[0], "yes")
        self.assertEqual(suggest_eligibility({"Product Description": "Google Pixel 7a",
                                              "Product Type": "Telephones or Telephone Accessories"})[0], "yes")
        self.assertEqual(suggest_eligibility({"Product Description": "Samsung A13 cell phone",
                                              "Product Type": "Telephones or Telephone Accessories"})[0], "yes")

    def test_ambiguous_hazard_is_left_unlabeled(self):
        label, hits = suggest_hazard("The phone became hot and then emitted smoke")
        self.assertIsNone(label)
        self.assertEqual(set(hits), {"thermal_overheating", "fire_smoke"})


if __name__ == "__main__":
    unittest.main()
