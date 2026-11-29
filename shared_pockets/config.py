def build_borrower_configs():
    borrower_configs = {
        1:{
            "table_name" : "members",
            "borrower_type" : "member"
        },

        2:{
            "table_name" : "borrowers",
            "borrower_type" : "external"
        }
    }

    for borrower_config in borrower_configs.values():
        table_name = borrower_config["table_name"]

        borrower_config["singular_name"] = table_name[:-1]
        borrower_config["display_label"] = table_name.upper()

    return borrower_configs

BORROWER_CONFIGS = build_borrower_configs()