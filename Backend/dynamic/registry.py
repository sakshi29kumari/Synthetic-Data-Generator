from dynamic.generators.int_generator import generate as int_generate

from dynamic.generators.enum_generator import generate as enum_generate

from dynamic.generators.string_generator import generate as string_generate

from dynamic.generators.float_generator import generate as float_generate

from dynamic.generators.boolean_generator import generate as boolean_generate

from dynamic.generators.date_generator import generate as date_generate

from dynamic.generators.pattern_generator import generate as pattern_generate

from dynamic.generators.faker_generator import *


generator_registry={

"int":int_generate,

"string":string_generate,

"enum":enum_generate,

"float":float_generate,

"boolean":boolean_generate,

"date":date_generate,

"pattern":pattern_generate,

"name":generate_name,

"email":generate_email,

"phone":generate_phone,

"city":generate_city,

"country":generate_country,

"company":generate_company,

"address":generate_address

}